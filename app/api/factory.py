"""Composition root for the authenticated job API."""

from asyncio import to_thread
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.dashboard import create_router as dashboard_router
from app.api.routes.discovery import create_router as discovery_router
from app.api.routes.health import create_router as health_router
from app.api.routes.job_creation import create_router
from app.application.dashboard import GetDashboard
from app.application.discovery import Discovery
from app.application.identity import Identity
from app.application.jobs import AdvanceJobStatus, CreateJob
from app.core.config import JobApiSettings as JobApiSettings
from app.infrastructure.repositories.dashboard import SqlDashboardTransactions
from app.infrastructure.repositories.discovery import SqlDiscoveryTransactions
from app.infrastructure.repositories.identity import SqlIdentityStore
from app.infrastructure.repositories.job_creation import SqlJobTransactions
from app.infrastructure.repositories.job_progression import SqlProgressionTransactions
from app.infrastructure.security import ScryptPasswords, SignedTokens
from app.middleware.lifecycle import Platform
from app.middleware.platform import install_http_platform


def create_app(settings: JobApiSettings | None = None) -> FastAPI:
    config = settings if settings is not None else JobApiSettings()
    if config.token_signing_key is None:
        raise ValueError("JOB_TRACKER_TOKEN_SIGNING_KEY is required")
    raw_key = config.token_signing_key.get_secret_value()
    try:
        key = bytes.fromhex(raw_key)
    except ValueError:
        raise ValueError("JOB_TRACKER_TOKEN_SIGNING_KEY must be hexadecimal") from None
    if len(raw_key) != 64 or len(key) != 32:
        raise ValueError("JOB_TRACKER_TOKEN_SIGNING_KEY must encode 32 bytes")
    tokens = SignedTokens(key)
    platform = Platform(config)
    database = platform.database
    if database is None:
        raise ValueError("JOB_TRACKER_DATABASE_URL is required")
    identity = Identity(SqlIdentityStore(database), ScryptPasswords(), tokens)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            try:
                await database.close()
            finally:
                await to_thread(platform.telemetry.provider.shutdown)

    app = FastAPI(
        title="Job Tracker",
        debug=False,
        openapi_url=(
            "/openapi.json"
            if config.environment in {"development", "testing"}
            else None
        ),
        lifespan=lifespan,
    )
    install_http_platform(app, platform.telemetry, database.ready)
    app.include_router(health_router())
    app.include_router(
        create_router(
            identity,
            CreateJob(SqlJobTransactions(database)),
            AdvanceJobStatus(SqlProgressionTransactions(database)),
        )
    )
    app.include_router(
        discovery_router(identity, Discovery(SqlDiscoveryTransactions(database)))
    )
    app.include_router(
        dashboard_router(identity, GetDashboard(SqlDashboardTransactions(database)))
    )
    return app
