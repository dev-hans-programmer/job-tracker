import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.factory import JobApiSettings, create_app

ROOT = "/api/v1"


def authenticate(client: TestClient) -> dict[str, str]:
    credentials = {"email": f"{uuid4().hex}@example.com", "password": uuid4().hex}
    assert client.post(f"{ROOT}/auth/register", json=credentials).status_code == 201
    login = client.post(f"{ROOT}/auth/login", json=credentials)
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def create_job(client: TestClient, headers: dict[str, str], role: str) -> str:
    response = client.post(
        f"{ROOT}/jobs", headers=headers, json={"company": "Acme", "role": role}
    )
    assert response.status_code == 201
    return str(response.json()["id"])


def test_interviews_search_and_filter() -> None:
    url = os.getenv("JOB_TRACKER_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requires a disposable PostgreSQL database migrated to head")
    app = create_app(
        JobApiSettings(
            environment="testing",
            database_url=SecretStr(url),
            token_signing_key=SecretStr(uuid4().hex + uuid4().hex),
        )
    )
    with TestClient(app) as client:
        assert client.get(f"{ROOT}/jobs").status_code == 401
        owner, stranger = authenticate(client), authenticate(client)
        job = create_job(client, owner, "100% Backend")
        other = create_job(client, owner, "100x Backend")
        create_job(client, stranger, "100% Backend")
        transition = client.post(
            f"{ROOT}/specified-status-progressions",
            headers=owner,
            json={"job_id": job, "status": "Interview"},
        )
        assert transition.status_code == 201
        assert client.get(f"{ROOT}/jobs/{job}", headers=stranger).status_code == 404
        found = client.get(f"{ROOT}/jobs", headers=owner, params={"q": "100% backend"})
        assert found.status_code == 200
        assert [item["id"] for item in found.json()] == [job]
        filtered = client.get(
            f"{ROOT}/jobs",
            headers=owner,
            params={"status": "Interview", "company": "acme"},
        )
        assert filtered.status_code == 200
        assert [item["id"] for item in filtered.json()] == [job]
        first = client.get(f"{ROOT}/jobs", headers=owner, params={"limit": 1})
        second = client.get(
            f"{ROOT}/jobs",
            headers=owner,
            params={"limit": 1, "after": first.headers["X-Next-Cursor"]},
        )
        assert [first.json()[0]["id"], second.json()[0]["id"]] == sorted([job, other])
        assert "X-Next-Cursor" not in second.headers

        rounds = f"{ROOT}/tracking-job-applications"
        draft = {"job_id": job, "name": "  Technical panel  "}
        denied = client.post(rounds, headers=stranger, json=draft)
        assert denied.status_code == 404
        assert denied.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
        assert denied.json()["request_id"]
        assert (
            client.post(rounds, headers=owner, json={**draft, "name": ""}).status_code
            == 422
        )
        created = client.post(rounds, headers=owner, json=draft)
        assert created.status_code == 201
        record = created.json()
        assert record["name"] == "Technical panel"
        assert record["job_id"] == job
        detail = f"{rounds}/{record['id']}"
        assert client.get(detail, headers=owner).json() == record
        assert client.get(detail, headers=stranger).status_code == 404
        assert client.get(rounds, headers=owner, params={"job_id": job}).json() == [
            record
        ]
        assert client.get(rounds, headers=stranger, params={"job_id": job}).json() == []
