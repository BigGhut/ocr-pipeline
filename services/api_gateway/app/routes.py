import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from redis import Redis
from slowapi import Limiter
from slowapi.util import get_remote_address

from services.api_gateway.app.dependencies import get_redis, get_storage
from shared.queues import cpu_queue
from shared.schemas import JobResponse, JobStatus
from shared.storage import Storage

router = APIRouter()
limiter = Limiter(key_func=get_remote_address)


@router.post("/pdf", status_code=202)
@limiter.limit("5/minute")
async def upload_pdf(
    request: Request,
    file: UploadFile = File(...),
    storage: Storage = Depends(get_storage),
    redis: Redis = Depends(get_redis),
):
    if file.content_type != "application/pdf":
        raise HTTPException(400, "Only PDF files are accepted")
    if file.size and file.size > 50 * 1024 * 1024:
        raise HTTPException(400, "File exceeds 50MB limit")

    job_id = str(uuid.uuid4())
    data = await file.read()
    storage.save(f"pdfs/{job_id}/input.pdf", data)

    redis.set(f"job:{job_id}:status", JobStatus.PENDING.value)
    redis.set(f"job:{job_id}:progress", "0")

    cpu_queue.enqueue(
        "services.cpu_worker.app.handlers.handle_render_pdf",
        job_id,
        job_timeout=600,
    )

    return {"job_id": job_id, "status": JobStatus.PENDING.value}


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    redis: Redis = Depends(get_redis),
    storage: Storage = Depends(get_storage),
):
    status_raw = redis.get(f"job:{job_id}:status")
    if not status_raw:
        raise HTTPException(404, "Job not found")

    progress = int(redis.get(f"job:{job_id}:progress") or 0)

    result = None
    if status_raw.decode() == JobStatus.COMPLETE.value:
        try:
            summary = storage.load(f"pdfs/{job_id}/summary.txt").decode()
            result = {"summary": summary}
        except Exception:
            result = {}

    return JobResponse(
        job_id=job_id,
        status=JobStatus(status_raw.decode()),
        progress=progress,
        result=result,
    )


@router.get("/health")
async def health(request: Request, redis: Redis = Depends(get_redis)):
    checks = {"redis": "unknown", "storage": "unknown"}
    try:
        redis.ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "error"

    storage = request.app.state.storage
    try:
        storage.save("healthcheck", b"ok")
        checks["storage"] = "ok"
    except Exception:
        checks["storage"] = "error"

    all_ok = all(v == "ok" for v in checks.values())
    return {"status": "ok" if all_ok else "degraded", "checks": checks}
