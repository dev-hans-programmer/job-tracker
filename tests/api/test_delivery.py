from secrets import token_hex

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import JobApiSettings
from app.main import create_app


def test_canonical_factory_exposes_versioned_routes_and_rejects_anonymous_access() -> (
    None
):
    settings = JobApiSettings(
        environment="testing",
        database_url=SecretStr("postgresql+asyncpg://localhost/unused"),
        token_signing_key=SecretStr(token_hex(32)),
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/health/live").json() == {"status": "ok"}
        paths = client.get("/openapi.json").json()["paths"]
        for resource in (
            "jobs",
            "specified-status-progressions",
            "tracking-job-applications",
        ):
            path = f"/api/v1/{resource}"
            assert {"get", "post"} <= paths[path].keys()
            assert "get" in paths[f"{path}/{{id}}"]
        assert "post" in paths["/api/v1/auth/register"]
        assert "post" in paths["/api/v1/auth/login"]
        assert "get" in paths["/api/v1/dashboard"]

        response = client.get("/api/v1/dashboard")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"
        assert response.json()["request_id"] == response.headers["X-Request-ID"]
        assert (
            "job_tracker_http_request_duration_seconds" in client.get("/metrics").text
        )


def test_production_disables_public_schema() -> None:
    settings = JobApiSettings(
        environment="production",
        database_url=SecretStr("postgresql+asyncpg://localhost/unused"),
        token_signing_key=SecretStr(token_hex(32)),
    )
    with TestClient(create_app(settings)) as client:
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
