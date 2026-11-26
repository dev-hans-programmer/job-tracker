from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.dashboard import DashboardReader
from app.domain.jobs import JobStatus
from app.infrastructure.database.models import JobRecord
from app.infrastructure.database.runtime import Database


class SqlDashboardReader:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def status_counts(self, owner_id: UUID) -> dict[JobStatus, int]:
        statement = (
            select(JobRecord.status, func.count())
            .where(JobRecord.owner_id == owner_id)
            .group_by(JobRecord.status)
        )
        rows = await self.session.execute(statement)
        return {JobStatus(status): count for status, count in rows.tuples()}


class SqlDashboardTransactions:
    def __init__(self, database: Database) -> None:
        self.database = database

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[DashboardReader]:
        async with self.database.transaction() as session:
            yield SqlDashboardReader(session)
