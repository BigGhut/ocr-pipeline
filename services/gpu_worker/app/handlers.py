import gc
import io
import os
import tempfile
import wave

import httpx
import torch
from redis import Redis

from services.gpu_worker.app.ocr_engine import OCREngine
from shared.config import get_settings
from shared.logging import logger
from shared.queues import cpu_queue, gpu_queue
from shared.schemas import OCRResult
from shared.storage import create_storage


def handle_ocr(job_id: str):
    cfg = get_settings()
    r = Redis.from_url(cfg.redis_url)
    storage = create_storage()

    try:
        r.set(f"job:{job_id}:status", "ocr")
        r.set(f"job:{job_id}:progress", "35")
        logger.info("ocr_started", job_id=job_id)

        total_pages = int(r.get(f"job:{job_id}:total_pages") or 0)
        all_text = []
        total_confidence = 0.0
        page_count = 0

        with OCREngine() as ocr:
            for i in range(1, total_pages + 1):
                key = f"pdfs/{job_id}/pages/page_{i:03d}.png"
                img_bytes = storage.load(key)

                with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                    tmp.write(img_bytes)
                    tmp_path = tmp.name

                result = ocr.predict(tmp_path)
                os.unlink(tmp_path)

                page_text_parts = []
                page_conf_sum = 0.0
                page_conf_count = 0

                if result and result[0]:
                    res = result[0]
                    if hasattr(res, 'rec_texts'):
                        texts = res.rec_texts
                        scores = res.rec_scores
                    elif isinstance(res, dict):
                        texts = res.get('rec_texts', [])
                        scores = res.get('rec_scores', [])
                    else:
                        texts = []
                        scores = []
                    for text, conf in zip(texts, scores):
                        page_text_parts.append(text)
                        page_conf_sum += conf
                        page_conf_count += 1

                line = " ".join(page_text_parts)
                all_text.append(line)
                if page_conf_count > 0:
                    total_confidence += page_conf_sum / page_conf_count
                    page_count += 1

                progress = 35 + int((i / total_pages) * 25)
                r.set(f"job:{job_id}:progress", str(progress))

        full_text = "\n".join(all_text)
        avg_confidence = total_confidence / page_count if page_count > 0 else 0.0

        ocr_result = OCRResult(
            text=full_text,
            confidence=round(avg_confidence, 4),
            num_pages=total_pages,
        )
        storage.save(
            f"pdfs/{job_id}/ocr_result.json",
            ocr_result.model_dump_json(indent=2).encode(),
        )

        r.set(f"job:{job_id}:progress", "60")
        logger.info(
            "ocr_complete",
            job_id=job_id,
            pages=total_pages,
            confidence=avg_confidence,
            text_len=len(full_text),
        )

        cpu_queue.enqueue(
            "services.cpu_worker.app.handlers.handle_postprocess",
            job_id,
            job_timeout=600,
        )
    except Exception as e:
        logger.error("ocr_failed", job_id=job_id, error=str(e))
        r.set(f"job:{job_id}:status", "failed")
        r.set(f"job:{job_id}:error", str(e))


def handle_summarize(job_id: str):
    cfg = get_settings()
    r = Redis.from_url(cfg.redis_url)
    storage = create_storage()

    try:
        r.set(f"job:{job_id}:status", "summarizing")
        r.set(f"job:{job_id}:progress", "70")
        logger.info("summarize_started", job_id=job_id)

        cleaned_text = storage.load(f"pdfs/{job_id}/cleaned_text.txt").decode()

        response = httpx.post(
            f"{cfg.ollama_url}/api/generate",
            json={
                "model": "llama3.1:8b",
                "prompt": (
                    "Ты — ассистент, который составляет краткие сводки документов на русском языке."
                    "Отвечай ТОЛЬКО на русском языке. Не используй английский язык в ответе."
                    "Напиши краткую сводку документа (5-7 предложений):\n\n"
                    f"{cleaned_text}"
                ),
                "stream": False,
                "options": {"num_gpu": 1, "temperature": 0.3},
            },
            timeout=180,
        )
        response.raise_for_status()
        summary = response.json()["response"]

        # Translate to Russian if response contains English
        if any(c.isascii() and c.isalpha() for c in summary):
            translate_resp = httpx.post(
                f"{cfg.ollama_url}/api/generate",
                json={
                    "model": "llama3.1:8b",
                    "prompt": (
                        "Переведи следующий текст на русский язык. "
                        "Сохрани смысл и структуру. Отвечай ТОЛЬКО на русском:\n\n"
                        f"{summary}"
                    ),
                    "stream": False,
                    "options": {"num_gpu": 1, "temperature": 0.3},
                },
                timeout=180,
            )
            translate_resp.raise_for_status()
            summary = translate_resp.json()["response"]

        storage.save(f"pdfs/{job_id}/summary.txt", summary.encode())

        r.set(f"job:{job_id}:progress", "85")
        logger.info("summarize_complete", job_id=job_id, summary_len=len(summary))

        gpu_queue.enqueue(
            "services.gpu_worker.app.handlers.handle_tts",
            job_id,
            job_timeout=600,
        )
    except Exception as e:
        logger.error("summarize_failed", job_id=job_id, error=str(e))
        r.set(f"job:{job_id}:status", "failed")
        r.set(f"job:{job_id}:error", str(e))


def handle_tts(job_id: str):
    cfg = get_settings()
    r = Redis.from_url(cfg.redis_url)
    storage = create_storage()

    try:
        r.set(f"job:{job_id}:status", "tts")
        r.set(f"job:{job_id}:progress", "88")
        logger.info("tts_started", job_id=job_id)

        device = torch.device(cfg.gpu_device if torch.cuda.is_available() else "cpu")

        model, example_text = torch.hub.load(
            repo_or_dir="snakers4/silero-models",
            model="silero_tts",
            language="ru",
            speaker="v5_ru",
            trust_repo=True,
        )
        model.to(device)

        summary = storage.load(f"pdfs/{job_id}/summary.txt").decode()

        # Silero TTS has text length limit (~1000 chars)
        if len(summary) > 1000:
            summary = summary[:997] + "..."

        audio_tensor = model.apply_tts(
            text=summary,
            speaker="xenia",
            sample_rate=24000,
            put_accent=True,
            put_yo=True,
        )

        del model
        gc.collect()

        audio_np = (audio_tensor * 32767).numpy().astype("int16")

        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(audio_np.tobytes())
        audio_bytes = buf.getvalue()

        storage.save(f"pdfs/{job_id}/audio.wav", audio_bytes)

        r.set(f"job:{job_id}:status", "complete")
        r.set(f"job:{job_id}:progress", "100")
        logger.info(
            "tts_complete",
            job_id=job_id,
            audio_bytes=len(audio_bytes),
            duration_sec=len(audio_np) / 24000,
        )
    except Exception as e:
        logger.error("tts_failed", job_id=job_id, error=str(e))
        r.set(f"job:{job_id}:status", "failed")
        r.set(f"job:{job_id}:error", str(e))
