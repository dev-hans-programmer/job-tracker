import os
from uuid import uuid4

import pytest
from fastapi import FastAPI, Request
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.core.config import Settings
from app.domain.errors import ResourceNotFoundError
from app.infrastructure.database.runtime import Database, create_engine
from app.infrastructure.repositories.records import JobRepository, UserRepository
from app.middleware.lifecycle import Platform


@pytest.mark.asyncio
async def test_operational_http_contract() -> None:
    platform = Platform(Settings(environment="testing", database_url=None))
    app = FastAPI(lifespan=platform.lifespan)
    platform.install(app)

    @app.get("/missing")
    async def missing() -> None:
        raise ResourceNotFoundError(metadata={"private": "never return this"})

    @app.get("/broken")
    async def broken(request: Request) -> None:
        raise RuntimeError("private credential")

    async with (
        platform.lifespan(app),
        AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://test",
        ) as client,
    ):
        for path, status, code in (
            ("/missing", 404, "RESOURCE_NOT_FOUND"),
            ("/broken", 500, "INTERNAL_ERROR"),
            ("/health/ready", 503, "NOT_READY"),
        ):
            response = await client.get(path)
            assert response.status_code == status
            body = response.json()
            assert body["request_id"] == response.headers["x-request-id"]
            assert body["error"]["code"] == code
            assert body["error"]["details"] == {}
            assert "private" not in response.text
        metrics = await client.get("/metrics")
        assert 'route="/missing",status="404"' in metrics.text


@pytest.mark.asyncio
async def test_postgres_rollback_and_ownership() -> None:
    url = os.environ.get("JOB_TRACKER_TEST_DATABASE_URL")
    if not url:
        pytest.skip("requires an isolated PostgreSQL database upgraded to head")
    database = Database(create_engine(Settings(database_url=SecretStr(url))), 2)
    try:
        assert await database.ready()
        with pytest.raises(RuntimeError, match="rollback test"):
            async with database.transaction() as session:
                owner = await UserRepository(session).create(
                    f"{uuid4().hex}@example.org", "unused-test-hash"
                )
                job = await JobRepository(session).create(owner.id, "Backend role")
                assert await JobRepository(session).get(uuid4(), job.id) is None
                assert await JobRepository(session).get(owner.id, job.id) is not None
                owner_id = owner.id
                raise RuntimeError("rollback test")
        async with database.transaction() as session:
            assert await UserRepository(session).get(owner_id) is None
    finally:
        await database.close()
