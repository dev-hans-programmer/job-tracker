from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from app.domain.errors import ResourceNotFoundError
from app.domain.jobs import (
    JobApplication,
    JobStatus,
    NewJob,
    StatusProgression,
    validate_transition,
)


class JobWriter(Protocol):
    async def add(self, owner_id: UUID, job: NewJob) -> JobApplication: ...


class JobTransactions(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[JobWriter]: ...


class CreateJob:
    def __init__(self, transaction: JobTransactions) -> None:
        self.transaction = transaction

    async def __call__(self, owner_id: UUID, job: NewJob) -> JobApplication:
        async with self.transaction() as writer:
            return await writer.add(owner_id, job)


class ProgressionWriter(Protocol):
    async def lock_status(self, owner_id: UUID, job_id: UUID) -> JobStatus | None: ...

    async def record_progression(
        self, owner_id: UUID, job_id: UUID, target: JobStatus
    ) -> StatusProgression: ...


class ProgressionTransactions(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[ProgressionWriter]: ...


class AdvanceJobStatus:
    def __init__(self, transaction: ProgressionTransactions) -> None:
        self.transaction = transaction

    async def __call__(
        self, owner_id: UUID, job_id: UUID, target: JobStatus
    ) -> StatusProgression:
        async with self.transaction() as writer:
            current = await writer.lock_status(owner_id, job_id)
            if current is None:
                raise ResourceNotFoundError()
            validate_transition(current, target)
            return await writer.record_progression(owner_id, job_id, target)
