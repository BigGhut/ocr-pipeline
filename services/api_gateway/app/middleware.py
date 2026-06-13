import os
from functools import lru_cache

from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware


@lru_cache()
def get_api_keys() -> set[str]:
    keys_str = os.environ.get("API_KEYS", "")
    if not keys_str:
        return set()
    return {k.strip() for k in keys_str.split(",") if k.strip()}


class APIKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Skip auth for health check and docs
        if request.url.path in ("/health", "/docs", "/redoc", "/openapi.json"):
            return await call_next(request)

        api_keys = get_api_keys()
        if not api_keys:
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")
        if not api_key or api_key not in api_keys:
            raise HTTPException(status_code=401, detail="Invalid or missing API key")

        return await call_next(request)
