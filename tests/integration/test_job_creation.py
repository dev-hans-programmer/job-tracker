import os
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import delete, select

from app.api.factory import JobApiSettings, create_app
from app.infrastructure.database.models import JobRecord, UserRecord
from app.infrastructure.database.runtime import Database, create_engine


@pytest.mark.asyncio
async def test_job_creation_requires_authentication() -> None:
    app = create_app(
        JobApiSettings(
            environment="testing",
            database_url=SecretStr("postgresql+asyncpg://127.0.0.1/unused"),
            token_signing_key=SecretStr("ab" * 32),
        )
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        response = await client.post("/api/v1/jobs", json={"company": "A", "role": "B"})
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.json()["request_id"] == response.headers["x-request-id"]
        schema = (await client.get("/openapi.json")).json()
        operation = schema["paths"]["/api/v1/jobs"]["post"]
        assert operation["security"] == [{"HTTPBearer": []}]
        assert "201" in operation["responses"]


@pytest.mark.asyncio
async def test_register_login_and_persist_owned_job() -> None:
    url = os.environ.get("JOB_TRACKER_TEST_DATABASE_URL")
    if not url:
        pytest.skip("requires a disposable PostgreSQL database migrated to head")
    settings = JobApiSettings(
        environment="testing",
        database_url=SecretStr(url),
        token_signing_key=SecretStr("ab" * 32),
    )
    app = create_app(settings)
    database = Database(create_engine(settings), 2)
    email = f"{uuid4().hex}@example.org"
    credentials = {"email": email, "password": "a long test password"}
    try:
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            registration = await client.post("/api/v1/auth/register", json=credentials)
            assert registration.status_code == 201
            assert "password_hash" not in registration.json()
            owner = UUID(registration.json()["id"])
            duplicate = await client.post("/api/v1/auth/register", json=credentials)
            assert duplicate.status_code == 409
            failed = await client.post(
                "/api/v1/auth/login", json={**credentials, "password": "wrong"}
            )
            assert failed.status_code == 401
            login = await client.post("/api/v1/auth/login", json=credentials)
            assert login.status_code == 200
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            payload = {"company": " Acme ", "role": " Backend Engineer "}
            forged = await client.post(
                "/api/v1/jobs",
                headers=headers,
                json={**payload, "owner_id": str(uuid4())},
            )
            assert forged.status_code == 422
            response = await client.post("/api/v1/jobs", headers=headers, json=payload)
            assert response.status_code == 201
            body = response.json()
            assert body["company"] == "Acme"
            assert body["role"] == body["name"] == "Backend Engineer"
            assert "owner_id" not in body
            async with database.transaction() as session:
                row = await session.scalar(
                    select(JobRecord).where(JobRecord.id == UUID(body["id"]))
                )
                assert row is not None
                assert (row.owner_id, row.company, row.role) == (
                    owner,
                    "Acme",
                    "Backend Engineer",
                )
    finally:
        try:
            async with database.transaction() as session:
                await session.execute(
                    delete(UserRecord).where(UserRecord.email == email)
                )
        finally:
            await database.close()
