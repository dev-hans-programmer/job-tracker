import os
from asyncio import gather
from secrets import token_hex
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.core.config import JobApiSettings
from app.main import create_app


@pytest.mark.asyncio
async def test_application_lifecycle_through_canonical_factory() -> None:
    url = os.getenv("JOB_TRACKER_TEST_DATABASE_URL")
    if not url:
        pytest.skip("JOB_TRACKER_TEST_DATABASE_URL is required")
    app = create_app(
        JobApiSettings(
            environment="testing",
            database_url=SecretStr(url),
            token_signing_key=SecretStr(token_hex(32)),
        )
    )
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        assert (await client.get("/health/ready")).status_code == 200

        async def register_and_login() -> dict[str, str]:
            credentials = {
                "email": f"delivery-{uuid4().hex}@example.com",
                "password": token_hex(16),
            }
            registration = await client.post("/api/v1/auth/register", json=credentials)
            assert registration.status_code == 201
            assert "password_hash" not in registration.json()
            login = await client.post("/api/v1/auth/login", json=credentials)
            assert login.status_code == 200
            return {"Authorization": f"Bearer {login.json()['access_token']}"}

        owner = await register_and_login()
        other = await register_and_login()
        jobs = "/api/v1/jobs"
        created = await client.post(
            jobs,
            headers=owner,
            json={"company": "Acme", "role": "Platform Engineer", "salary": "100.25"},
        )
        assert created.status_code == 201
        job = created.json()
        assert (job["company"], job["role"], job["salary"], job["status"]) == (
            "Acme",
            "Platform Engineer",
            "100.25",
            "Applied",
        )
        job_id = job["id"]
        assert (await client.get(f"{jobs}/{job_id}", headers=other)).status_code == 404

        async def advance(status: str) -> int:
            response = await client.post(
                "/api/v1/specified-status-progressions",
                headers=owner,
                json={"job_id": job_id, "status": status},
            )
            return response.status_code

        assert sorted(await gather(advance("Interview"), advance("Interview"))) == [
            201,
            409,
        ]
        rounds = await client.post(
            "/api/v1/tracking-job-applications",
            headers=owner,
            json={"job_id": job_id, "name": "Technical panel"},
        )
        assert rounds.status_code == 201
        assert rounds.json()["job_id"] == job_id
        matches = await client.get(
            jobs,
            headers=owner,
            params={"q": "platform", "company": "acme", "status": "Interview"},
        )
        assert matches.status_code == 200
        assert [item["id"] for item in matches.json()] == [job_id]
        assert await advance("Offer") == 201
        assert await advance("Rejected") == 201
        assert await advance("Interview") == 409

        dashboard = await client.get("/api/v1/dashboard", headers=owner)
        assert dashboard.status_code == 200
        assert dashboard.json() == {
            "total": 1,
            "applied": 0,
            "interview": 0,
            "offer": 0,
            "rejected": 1,
        }
        other_dashboard = await client.get("/api/v1/dashboard", headers=other)
        assert other_dashboard.status_code == 200
        assert other_dashboard.json()["total"] == 0
