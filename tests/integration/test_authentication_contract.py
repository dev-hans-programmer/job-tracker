import os
from collections.abc import Iterator
from secrets import token_hex
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.factory import JobApiSettings, create_app


@pytest.fixture
def client() -> Iterator[TestClient]:
    url = os.getenv("JOB_TRACKER_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requires a migrated disposable PostgreSQL database")
    settings = JobApiSettings(
        environment="testing",
        database_url=SecretStr(url),
        token_signing_key=SecretStr(token_hex(32)),
    )
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def register(client: TestClient) -> dict[str, str]:
    credentials = {
        "email": f"{uuid4().hex}@example.com",
        "password": token_hex(16),
    }
    response = client.post("/api/v1/auth/register", json=credentials)
    assert response.status_code == 201
    assert "password_hash" not in response.json()
    return credentials


def login(client: TestClient, credentials: dict[str, str]) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json=credentials)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_login_success_and_invalid_credentials(client: TestClient) -> None:
    credentials = register(client)
    headers = login(client, credentials)
    assert client.get("/api/v1/jobs", headers=headers).status_code == 200
    response = client.post(
        "/api/v1/auth/login", json={**credentials, "password": token_hex(16)}
    )
    assert response.status_code == 401
    assert "access_token" not in response.json()
    assert response.json()["error"]["code"]


def test_missing_token(client: TestClient) -> None:
    response = client.post("/api/v1/jobs", json={"company": "Acme", "role": "Engineer"})
    assert response.status_code == 401
    assert response.json()["error"]["code"]


def test_cross_user_denial(client: TestClient) -> None:
    owner = login(client, register(client))
    other = login(client, register(client))
    created = client.post(
        "/api/v1/jobs", json={"company": "Acme", "role": "Engineer"}, headers=owner
    )
    assert created.status_code == 201
    job_id = created.json()["id"]
    assert client.get(f"/api/v1/jobs/{job_id}", headers=other).status_code == 404
    denied = client.post(
        "/api/v1/specified-status-progressions",
        json={"job_id": job_id, "status": "Interview"},
        headers=other,
    )
    assert denied.status_code == 404
    owned = client.get(f"/api/v1/jobs/{job_id}", headers=owner)
    assert owned.status_code == 200
    assert owned.json()["status"] == "Applied"
