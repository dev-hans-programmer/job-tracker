import os
from secrets import token_hex
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.factory import create_app
from app.core.config import JobApiSettings


@pytest.fixture
def auth_client() -> TestClient:
    url = os.getenv("JOB_TRACKER_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Requires a migrated disposable PostgreSQL database")
    return TestClient(
        create_app(
            JobApiSettings(
                environment="testing",
                database_url=SecretStr(url),
                token_signing_key=SecretStr(token_hex(32)),
            )
        )
    )


def register(client: TestClient) -> dict[str, str]:
    credentials = {
        "email": f"{uuid4().hex}@example.com",
        "password": token_hex(24),
    }
    response = client.post("/api/v1/auth/register", json=credentials)
    assert response.status_code == 201
    return credentials


def login(client: TestClient, credentials: dict[str, str]) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json=credentials)
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert isinstance(token, str) and token
    return {"Authorization": f"Bearer {token}"}


def test_login_success_and_invalid_credentials(auth_client: TestClient) -> None:
    with auth_client as client:
        credentials = register(client)
        headers = login(client, credentials)
        assert client.get("/api/v1/jobs", headers=headers).status_code == 200

        invalid = {**credentials, "password": credentials["password"] + "wrong"}
        response = client.post("/api/v1/auth/login", json=invalid)
        assert response.status_code == 401
        assert "access_token" not in response.json()


def test_missing_token_and_cross_user_denial(auth_client: TestClient) -> None:
    with auth_client as client:
        payload = {"company": "Acme", "role": "Engineer"}
        assert client.post("/api/v1/jobs", json=payload).status_code == 401

        owner = login(client, register(client))
        other = login(client, register(client))
        created = client.post("/api/v1/jobs", json=payload, headers=owner)
        assert created.status_code == 201
        path = f"/api/v1/jobs/{created.json()['id']}"
        assert client.get(path, headers=owner).status_code == 200
        assert client.get(path, headers=other).status_code == 404
