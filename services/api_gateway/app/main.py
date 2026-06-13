from fastapi import FastAPI
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from services.api_gateway.app.middleware import APIKeyMiddleware
from services.api_gateway.app.routes import limiter, router
from shared.storage import create_storage

app = FastAPI(title="OCR Pipeline API", version="0.1.0")

app.add_middleware(APIKeyMiddleware)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.state.storage = create_storage()

app.include_router(router)
