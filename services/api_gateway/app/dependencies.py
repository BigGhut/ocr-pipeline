from functools import lru_cache

from fastapi import Request
from redis import Redis

from shared.config import get_settings
from shared.storage import Storage


def get_storage(request: Request) -> Storage:
    return request.app.state.storage


@lru_cache()
def get_redis() -> Redis:
    return Redis.from_url(get_settings().redis_url)
