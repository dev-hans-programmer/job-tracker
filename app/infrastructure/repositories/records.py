"""Persistence adapters; callers supply the active transaction."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import undefer

from app.infrastructure.database.models import (
    JobRecord,
    SpecifiedStatusProgressionRecord,
    UserRecord,
)


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(self, email: str, password_hash: str) -> UserRecord:
        user = UserRecord(email=email, password_hash=password_hash)
        self.session.add(user)
        await self.session.flush()
        return user

    async def get(self, user_id: UUID) -> UserRecord | None:
        return await self.session.get(UserRecord, user_id)

    async def for_authentication(self, email: str) -> UserRecord | None:
        statement = (
            select(UserRecord)
            .options(undefer(UserRecord.password_hash))
            .where(UserRecord.email == email)
        )
        return await self.session.scalar(statement)


class OwnedRepository[Owned: (JobRecord, SpecifiedStatusProgressionRecord)]:
    def __init__(self, session: AsyncSession, model: type[Owned]) -> None:
        self.session = session
        self.model = model

    async def create(self, owner_id: UUID, name: str) -> Owned:
        record = self.model(owner_id=owner_id, name=name)
        self.session.add(record)
        await self.session.flush()
        return record

    async def get(
        self, owner_id: UUID, record_id: UUID, *, for_update: bool = False
    ) -> Owned | None:
        statement = select(self.model).where(
            self.model.owner_id == owner_id, self.model.id == record_id
        )
        if for_update:
            statement = statement.with_for_update().execution_options(
                populate_existing=True
            )
        return await self.session.scalar(statement)

    async def list(
        self, owner_id: UUID, *, limit: int = 50, after: UUID | None = None
    ) -> Sequence[Owned]:
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        statement = select(self.model).where(self.model.owner_id == owner_id)
        if after is not None:
            statement = statement.where(self.model.id > after)
        return (
            await self.session.scalars(statement.order_by(self.model.id).limit(limit))
        ).all()


class JobRepository(OwnedRepository[JobRecord]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, JobRecord)


class SpecifiedStatusProgressionRepository(
    OwnedRepository[SpecifiedStatusProgressionRecord]
):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session, SpecifiedStatusProgressionRecord)
