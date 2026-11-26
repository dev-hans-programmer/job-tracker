"""Async engine and explicit unit-of-work boundaries."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import make_url, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import ArgumentError, DBAPIError, IntegrityError, SQLAlchemyError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings
from app.domain.errors import (
    DatabaseError,
    DatabaseIntegrityError,
    DatabaseUnavailableError,
)


def database_url(settings: Settings) -> URL:
    if settings.database_url is None:
        raise ValueError("JOB_TRACKER_DATABASE_URL is required to enable storage")
    try:
        url = make_url(settings.database_url.get_secret_value())
    except (ArgumentError, ValueError):
        raise ValueError("Invalid JOB_TRACKER_DATABASE_URL") from None
    if url.drivername != "postgresql+asyncpg" or not url.database:
        raise ValueError("Storage requires a postgresql+asyncpg URL with a database")
    return url


def create_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        database_url(settings),
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_timeout_seconds,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={
            "timeout": settings.database_timeout_seconds,
            "command_timeout": settings.database_timeout_seconds,
        },
    )


class Database:
    def __init__(self, engine: AsyncEngine, readiness_timeout: float) -> None:
        self.engine = engine
        self.sessions = async_sessionmaker(engine, expire_on_commit=False)
        self.readiness_timeout = readiness_timeout

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[AsyncSession]:
        try:
            async with self.sessions.begin() as session:
                yield session
        except IntegrityError as exc:
            raise DatabaseIntegrityError() from exc
        except (PoolTimeout, OSError, TimeoutError) as exc:
            raise DatabaseUnavailableError() from exc
        except DBAPIError as exc:
            if exc.connection_invalidated:
                raise DatabaseUnavailableError() from exc
            raise DatabaseError() from exc
        except SQLAlchemyError as exc:
            raise DatabaseError() from exc

    async def ready(self) -> bool:
        try:
            async with asyncio.timeout(self.readiness_timeout):
                async with self.engine.connect() as connection:
                    await connection.execute(text("SELECT 1"))
        except (SQLAlchemyError, OSError, TimeoutError):
            return False
        return True

    async def close(self) -> None:
        await self.engine.dispose()
