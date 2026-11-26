import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.factory import JobApiSettings, create_app

BASE = "/api/v1"
PROGRESSIONS = f"{BASE}/specified-status-progressions"


def register_and_login(client: TestClient) -> dict[str, str]:
    credentials = {
        "email": f"{uuid4().hex}@example.com",
        "password": "integration-password-41",
    }
    assert client.post(f"{BASE}/auth/register", json=credentials).status_code == 201
    login = client.post(f"{BASE}/auth/login", json=credentials)
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_authenticated_salary_and_serialized_progression() -> None:
    url = os.getenv("JOB_TRACKER_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requires disposable PostgreSQL migrated to Alembic head")
    config = JobApiSettings(
        environment="testing",
        database_url=SecretStr(url),
        token_signing_key=SecretStr("ab" * 32),
    )
    with TestClient(create_app(config)) as client:
        owner = register_and_login(client)
        other = register_and_login(client)
        job = {"company": "Acme", "role": "Engineer", "salary": "123456.70"}
        assert (
            client.post(
                f"{BASE}/jobs", json={**job, "salary": "1.001"}, headers=owner
            ).status_code
            == 422
        )
        created = client.post(f"{BASE}/jobs", json=job, headers=owner)
        assert created.status_code == 201
        assert created.json()["salary"] == "123456.70"
        assert created.json()["status"] == "Applied"
        body = {"job_id": created.json()["id"], "status": "Interview"}
        assert client.post(PROGRESSIONS, json=body).status_code == 401
        assert client.post(PROGRESSIONS, json=body, headers=other).status_code == 404
        skipped = client.post(
            PROGRESSIONS, json={**body, "status": "Offer"}, headers=owner
        )
        assert skipped.status_code == 409
        assert skipped.json()["error"]["code"] == "INVALID_STATE"
        assert skipped.json()["request_id"]

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(client.post, PROGRESSIONS, json=body, headers=owner)
            second = pool.submit(client.post, PROGRESSIONS, json=body, headers=owner)
            assert sorted(
                [first.result().status_code, second.result().status_code]
            ) == [
                201,
                409,
            ]

        for status in ("Offer", "Rejected"):
            progression = client.post(
                PROGRESSIONS, json={**body, "status": status}, headers=owner
            )
            assert progression.status_code == 201
            assert progression.json()["status"] == status
            assert progression.json()["job_id"] == body["job_id"]
        assert client.post(PROGRESSIONS, json=body, headers=owner).status_code == 409
