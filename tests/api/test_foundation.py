import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


@pytest.mark.asyncio
async def test_liveness_and_schema() -> None:
    app = create_app(Settings(environment="testing"))
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/health/live")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        schema = await client.get("/openapi.json")
        assert schema.status_code == 200
        assert "get" in schema.json()["paths"]["/health/live"]


@pytest.mark.asyncio
async def test_production_disables_public_documentation() -> None:
    app = create_app(Settings(environment="production"))
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert (await client.get(path)).status_code == 404
        assert (await client.get("/health/live")).status_code == 200
