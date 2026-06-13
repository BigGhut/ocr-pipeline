from abc import ABC, abstractmethod
from io import BytesIO

from minio import Minio

from shared.config import get_settings


class Storage(ABC):
    @abstractmethod
    def save(self, key: str, data: bytes) -> str:
        ...

    @abstractmethod
    def load(self, key: str) -> bytes:
        ...

    @abstractmethod
    def exists(self, key: str) -> bool:
        ...

    @abstractmethod
    def delete(self, key: str) -> None:
        ...


class InMemoryStorage(Storage):
    def __init__(self):
        self._store: dict[str, bytes] = {}

    def save(self, key: str, data: bytes) -> str:
        self._store[key] = data
        return key

    def load(self, key: str) -> bytes:
        return self._store[key]

    def exists(self, key: str) -> bool:
        return key in self._store

    def delete(self, key: str) -> None:
        self._store.pop(key, None)


class MinioStorage(Storage):
    def __init__(self):
        cfg = get_settings()
        self.client = Minio(
            cfg.minio_endpoint,
            access_key=cfg.minio_access_key,
            secret_key=cfg.minio_secret_key,
            secure=False,
        )
        self.bucket = cfg.minio_bucket
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)

    def save(self, key: str, data: bytes) -> str:
        self.client.put_object(
            self.bucket, key, BytesIO(data), length=len(data)
        )
        return key

    def load(self, key: str) -> bytes:
        response = self.client.get_object(self.bucket, key)
        data = response.read()
        response.close()
        return data

    def exists(self, key: str) -> bool:
        try:
            self.client.stat_object(self.bucket, key)
            return True
        except Exception:
            return False

    def delete(self, key: str) -> None:
        self.client.remove_object(self.bucket, key)


def create_storage() -> Storage:
    cfg = get_settings()
    if cfg.storage_backend == "minio":
        return MinioStorage()
    return InMemoryStorage()
