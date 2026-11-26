import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.factory import JobApiSettings, create_app

DASHBOARD = "/api/v1/dashboard"


def settings(database_url: str) -> JobApiSettings:
    return JobApiSettings(
        environment="testing",
        database_url=SecretStr(database_url),
        token_signing_key=SecretStr("a1" * 32),
    )


def test_dashboard_requires_authentication() -> None:
    app = create_app(settings("postgresql+asyncpg://localhost/unused"))
    with TestClient(app) as client:
        response = client.get(DASHBOARD)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"
        assert response.json()["request_id"] == response.headers["X-Request-ID"]


def register_and_login(client: TestClient) -> dict[str, str]:
    credentials = {
        "email": f"dashboard-{uuid4().hex}@example.com",
        "password": "dashboard-test-password",
    }
    assert client.post("/api/v1/auth/register", json=credentials).status_code == 201
    result = client.post("/api/v1/auth/login", json=credentials)
    assert result.status_code == 200
    return {"Authorization": f"Bearer {result.json()['access_token']}"}


def test_dashboard_counts_current_status_and_excludes_other_owners() -> None:
    url = os.getenv("JOB_TRACKER_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requires a migrated disposable PostgreSQL database")

    with TestClient(create_app(settings(url))) as client:
        owner = register_and_login(client)
        other = register_and_login(client)
        jobs = "/api/v1/jobs"
        job = {"company": "Acme", "role": "Engineer"}
        assert client.post(jobs, headers=other, json=job).status_code == 201
        empty = client.get(DASHBOARD, headers=owner)
        assert empty.status_code == 200
        assert empty.json() == {
            "total": 0,
            "applied": 0,
            "interview": 0,
            "offer": 0,
            "rejected": 0,
        }

        created = client.post(jobs, headers=owner, json=job)
        assert created.status_code == 201
        assert client.post(jobs, headers=owner, json=job).status_code == 201
        for status in ("Interview", "Offer", "Rejected"):
            transition = client.post(
                "/api/v1/specified-status-progressions",
                headers=owner,
                json={"job_id": created.json()["id"], "status": status},
            )
            assert transition.status_code == 201

        result = client.get(DASHBOARD, headers=owner)
        assert result.status_code == 200
        assert result.headers["Cache-Control"] == "private, no-store"
        assert result.json() == {
            "total": 2,
            "applied": 1,
            "interview": 0,
            "offer": 0,
            "rejected": 1,
        }
