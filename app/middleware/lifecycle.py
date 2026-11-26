"""Composition helper; the host owns the existing liveness route."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import Settings
from app.core.telemetry import Telemetry
from app.infrastructure.database.runtime import Database, create_engine
from app.middleware.platform import install_http_platform


class Platform:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.database: Database | None = None
        self.telemetry = Telemetry(settings)

    async def ready(self) -> bool:
        return self.database is not None and await self.database.ready()

    def install(self, app: FastAPI) -> None:
        install_http_platform(app, self.telemetry, self.ready)

    @asynccontextmanager
    async def lifespan(self, app: FastAPI) -> AsyncIterator[None]:
        try:
            if self.settings.database_url is not None:
                self.database = Database(
                    create_engine(self.settings),
                    self.settings.readiness_timeout_seconds,
                )
            elif self.settings.environment in {"staging", "production"}:
                raise ValueError("JOB_TRACKER_DATABASE_URL is required")
            try:
                yield
            finally:
                database, self.database = self.database, None
                if database is not None:
                    await database.close()
        finally:
            await asyncio.to_thread(self.telemetry.provider.shutdown)
