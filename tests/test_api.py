from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.fixture
def app():
    from services.api_gateway.app.main import app

    return app


@pytest.mark.asyncio
async def test_health_endpoint(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "checks" in data


@pytest.mark.asyncio
async def test_upload_invalid_content_type(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/pdf", files={"file": ("test.txt", b"hello", "text/plain")})
        assert response.status_code == 400


@pytest.mark.asyncio
async def test_upload_pdf(app):
    mock_redis = MagicMock()
    mock_redis.set.return_value = True

    with patch("services.api_gateway.app.dependencies.get_redis", return_value=mock_redis):
        with patch("services.api_gateway.app.routes.cpu_queue.enqueue") as mock_enqueue:
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                pdf_bytes = b"%PDF-1.4 fake pdf content for testing"
                response = await client.post(
                    "/pdf",
                    files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
                )
                assert response.status_code == 202
                data = response.json()
                assert "job_id" in data
                assert data["status"] == "pending"
                mock_enqueue.assert_called_once()
