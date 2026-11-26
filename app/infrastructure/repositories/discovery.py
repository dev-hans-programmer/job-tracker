from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from uuid import UUID, uuid4

from sqlalchemy import Select, func, insert, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.domain.discovery import (
    InterviewRound,
    JobFilters,
    JobView,
    NewInterviewRound,
    PageRequest,
    ProgressionView,
)
from app.domain.jobs import JobStatus
from app.infrastructure.database.models import (
    InterviewRoundRecord,
    JobRecord,
    SpecifiedStatusProgressionRecord,
)
from app.infrastructure.database.runtime import Database


def bounded[T: tuple[object, ...]](
    stmt: Select[T], key: InstrumentedAttribute[UUID], page: PageRequest
) -> Select[T]:
    if page.after is not None:
        stmt = stmt.where(key > page.after)
    return stmt.order_by(key).limit(page.limit + 1)


def job_view(row: JobRecord) -> JobView:
    return JobView(
        row.id,
        row.name,
        row.company,
        row.role,
        row.created_at,
        row.updated_at,
        row.salary,
        JobStatus(row.status),
    )


def progression_view(row: SpecifiedStatusProgressionRecord) -> ProgressionView:
    return ProgressionView(
        row.id,
        row.name,
        row.job_id,
        JobStatus(row.name) if row.job_id is not None else None,
        row.created_at,
        row.updated_at,
    )


def round_view(row: InterviewRoundRecord) -> InterviewRound:
    return InterviewRound(row.id, row.job_id, row.name, row.created_at, row.updated_at)


class SqlDiscoveryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def jobs(
        self, owner: UUID, filters: JobFilters, page: PageRequest
    ) -> Sequence[JobView]:
        stmt = select(JobRecord).where(JobRecord.owner_id == owner)
        if filters.q is not None:
            stmt = stmt.where(
                or_(
                    JobRecord.name.icontains(filters.q, autoescape=True),
                    JobRecord.company.icontains(filters.q, autoescape=True),
                    JobRecord.role.icontains(filters.q, autoescape=True),
                )
            )
        if filters.company is not None:
            stmt = stmt.where(
                func.lower(JobRecord.company) == func.lower(filters.company)
            )
        if filters.status is not None:
            stmt = stmt.where(JobRecord.status == filters.status.value)
        rows = await self.session.scalars(bounded(stmt, JobRecord.id, page))
        return [job_view(row) for row in rows]

    async def job(self, owner: UUID, id: UUID) -> JobView | None:
        row = await self.session.scalar(
            select(JobRecord).where(JobRecord.owner_id == owner, JobRecord.id == id)
        )
        return job_view(row) if row is not None else None

    async def progressions(
        self, owner: UUID, page: PageRequest
    ) -> Sequence[ProgressionView]:
        model = SpecifiedStatusProgressionRecord
        stmt = select(model).where(model.owner_id == owner)
        rows = await self.session.scalars(bounded(stmt, model.id, page))
        return [progression_view(row) for row in rows]

    async def progression(self, owner: UUID, id: UUID) -> ProgressionView | None:
        model = SpecifiedStatusProgressionRecord
        row = await self.session.scalar(
            select(model).where(model.owner_id == owner, model.id == id)
        )
        return progression_view(row) if row is not None else None

    async def add_round(
        self, owner: UUID, draft: NewInterviewRound
    ) -> InterviewRound | None:
        model = InterviewRoundRecord
        owned_job = select(literal(uuid4()), JobRecord.id, literal(draft.name)).where(
            JobRecord.owner_id == owner, JobRecord.id == draft.job_id
        )
        stmt = (
            insert(model)
            .from_select(["id", "job_id", "name"], owned_job)
            .returning(model)
        )
        row = await self.session.scalar(stmt)
        return round_view(row) if row is not None else None

    async def rounds(
        self, owner: UUID, job_id: UUID | None, page: PageRequest
    ) -> Sequence[InterviewRound]:
        model = InterviewRoundRecord
        stmt = (
            select(model)
            .join(JobRecord, JobRecord.id == model.job_id)
            .where(JobRecord.owner_id == owner)
        )
        if job_id is not None:
            stmt = stmt.where(model.job_id == job_id)
        rows = await self.session.scalars(bounded(stmt, model.id, page))
        return [round_view(row) for row in rows]

    async def round(self, owner: UUID, id: UUID) -> InterviewRound | None:
        model = InterviewRoundRecord
        row = await self.session.scalar(
            select(model)
            .join(JobRecord, JobRecord.id == model.job_id)
            .where(JobRecord.owner_id == owner, model.id == id)
        )
        return round_view(row) if row is not None else None


class SqlDiscoveryTransactions:
    def __init__(self, database: Database) -> None:
        self.database = database

    @asynccontextmanager
    async def __call__(self) -> AsyncIterator[SqlDiscoveryRepository]:
        async with self.database.transaction() as session:
            yield SqlDiscoveryRepository(session)
