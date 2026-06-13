from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    redis_url: str = "redis://redis:6379/0"
    minio_endpoint: str = "minio:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "ocr-pipeline"
    storage_backend: str = "memory"
    ollama_url: str = "http://ollama:11434"
    gpu_device: str = "cuda"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
