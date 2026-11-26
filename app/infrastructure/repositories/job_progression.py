from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.jobs import JobStatus, StatusProgression
from app.infrastructure.database.models import (
    JobRecord,
    SpecifiedStatusProgressionRecord,
)
from app.infrastructure.database.runtime import Database


class JobProgressionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def lock_status(self, owner_id: UUID, job_id: UUID) -> JobStatus | None:
        status = await self.session.scalar(
            select(JobRecord.status)
            .where(JobRecord.owner_id == owner_id, JobRecord.id == job_id)
            .with_for_update()
        )
        return JobStatus(status) if status is not None else None

    async def record_progression(
        self, owner_id: UUID, job_id: UUID, target: JobStatus
    ) -> StatusProgression:
        updated = await self.session.execute(
            update(JobRecord)
            .where(JobRecord.owner_id == owner_id, JobRecord.id == job_id)
            .values(status=target.value)
            .returning(JobRecord.id)
        )
        updated_id = updated.scalar_one()
        row = SpecifiedStatusProgressionRecord(
            owner_id=owner_id, job_id=updated_id, name=target.value
        )
        self.session.add(row)
        await self.session.flush()
        return StatusProgression(
            row.id, row.name, updated_id, target, row.created_at, row.updated_at
        )


class SqlProgressionTransactions:
    def __init__(self, database: Database) -> None:
        self.database = database

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[JobProgressionRepository]:
        async with self.database.transaction() as session:
            yield JobProgressionRepository(session)
