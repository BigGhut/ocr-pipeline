from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    PENDING = "pending"
    RENDERING = "rendering"
    OCR = "ocr"
    POSTPROCESS = "postprocess"
    SUMMARIZING = "summarizing"
    TTS = "tts"
    COMPLETE = "complete"
    FAILED = "failed"


class Entity(BaseModel):
    type: str
    value: str
    confidence: float = 0.0


class OCRResult(BaseModel):
    text: str
    confidence: float
    entities: list[Entity] = []
    num_pages: int


class SummaryResult(BaseModel):
    summary: str


class AudioResult(BaseModel):
    format: str = "wav"
    duration_sec: float
    size_bytes: int


class JobResponse(BaseModel):
    job_id: str
    status: JobStatus
    progress: int = Field(default=0, ge=0, le=100)
    result: Optional[dict] = None
