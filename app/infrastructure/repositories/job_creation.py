from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.jobs import JobApplication, JobStatus, NewJob
from app.infrastructure.database.models import JobRecord
from app.infrastructure.database.runtime import Database


class JobCreationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, owner_id: UUID, job: NewJob) -> JobApplication:
        name = job.name if job.name is not None else job.role
        row = JobRecord(
            owner_id=owner_id,
            name=name,
            company=job.company,
            role=job.role,
            salary=job.salary,
            status=JobStatus.APPLIED.value,
        )
        self.session.add(row)
        await self.session.flush()
        return JobApplication(
            id=row.id,
            name=name,
            company=job.company,
            role=job.role,
            created_at=row.created_at,
            updated_at=row.updated_at,
            salary=row.salary,
            status=JobStatus(row.status),
        )


class SqlJobTransactions:
    def __init__(self, database: Database) -> None:
        self.database = database

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[JobCreationRepository]:
        async with self.database.transaction() as session:
            yield JobCreationRepository(session)
