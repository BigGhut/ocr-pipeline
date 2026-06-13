import json

from redis import Redis

from services.cpu_worker.app.postprocessor import clean_text, extract_entities
from services.cpu_worker.app.renderer import render_pdf_to_images
from shared.config import get_settings
from shared.logging import logger
from shared.queues import gpu_queue
from shared.storage import create_storage


def handle_render_pdf(job_id: str):
    cfg = get_settings()
    r = Redis.from_url(cfg.redis_url)
    storage = create_storage()

    try:
        r.set(f"job:{job_id}:status", "rendering")
        r.set(f"job:{job_id}:progress", "10")
        logger.info("render_pdf_started", job_id=job_id)

        pdf_bytes = storage.load(f"pdfs/{job_id}/input.pdf")
        pages = render_pdf_to_images(pdf_bytes)

        for i, page_bytes in enumerate(pages):
            key = f"pdfs/{job_id}/pages/page_{i+1:03d}.png"
            storage.save(key, page_bytes)

        r.set(f"job:{job_id}:progress", "30")
        r.set(f"job:{job_id}:total_pages", str(len(pages)))
        logger.info("render_pdf_complete", job_id=job_id, pages=len(pages))

        gpu_queue.enqueue(
            "services.gpu_worker.app.handlers.handle_ocr",
            job_id,
            job_timeout=1200,
        )
    except Exception as e:
        logger.error("render_pdf_failed", job_id=job_id, error=str(e))
        r.set(f"job:{job_id}:status", "failed")
        r.set(f"job:{job_id}:error", str(e))


def handle_postprocess(job_id: str):
    from shared.schemas import OCRResult

    cfg = get_settings()
    r = Redis.from_url(cfg.redis_url)
    storage = create_storage()

    try:
        r.set(f"job:{job_id}:status", "postprocess")
        r.set(f"job:{job_id}:progress", "62")
        logger.info("postprocess_started", job_id=job_id)

        ocr_json = storage.load(f"pdfs/{job_id}/ocr_result.json").decode()
        ocr_result = OCRResult(**json.loads(ocr_json))

        cleaned = clean_text(ocr_result.text)
        entities = extract_entities(cleaned)

        storage.save(f"pdfs/{job_id}/cleaned_text.txt", cleaned.encode())
        storage.save(
            f"pdfs/{job_id}/entities.json",
            json.dumps([e.model_dump() for e in entities], ensure_ascii=False, indent=2).encode(),
        )

        r.set(f"job:{job_id}:progress", "68")
        logger.info(
            "postprocess_complete",
            job_id=job_id,
            text_len=len(cleaned),
            entities_found=len(entities),
        )

        gpu_queue.enqueue(
            "services.gpu_worker.app.handlers.handle_summarize",
            job_id,
            job_timeout=600,
        )
    except Exception as e:
        logger.error("postprocess_failed", job_id=job_id, error=str(e))
        r.set(f"job:{job_id}:status", "failed")
        r.set(f"job:{job_id}:error", str(e))
