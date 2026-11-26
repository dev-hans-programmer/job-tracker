from collections.abc import Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.domain.discovery import (
    InterviewRound,
    JobFilters,
    JobView,
    NewInterviewRound,
    PageRequest,
    ProgressionView,
)
from app.domain.errors import ResourceNotFoundError


class Identified(Protocol):
    @property
    def id(self) -> UUID: ...


@dataclass(frozen=True, slots=True)
class Page[T]:
    items: tuple[T, ...]
    next_after: UUID | None


def make_page[T: Identified](rows: Sequence[T], request: PageRequest) -> Page[T]:
    items = tuple(rows[: request.limit])
    return Page(items, items[-1].id if len(rows) > request.limit else None)


def require_found[T](value: T | None) -> T:
    if value is None:
        raise ResourceNotFoundError()
    return value


class DiscoveryRepository(Protocol):
    async def jobs(
        self, owner: UUID, filters: JobFilters, page: PageRequest
    ) -> Sequence[JobView]: ...

    async def job(self, owner: UUID, id: UUID) -> JobView | None: ...

    async def progressions(
        self, owner: UUID, page: PageRequest
    ) -> Sequence[ProgressionView]: ...

    async def progression(self, owner: UUID, id: UUID) -> ProgressionView | None: ...

    async def add_round(
        self, owner: UUID, draft: NewInterviewRound
    ) -> InterviewRound | None: ...

    async def rounds(
        self, owner: UUID, job_id: UUID | None, page: PageRequest
    ) -> Sequence[InterviewRound]: ...

    async def round(self, owner: UUID, id: UUID) -> InterviewRound | None: ...


class DiscoveryTransactions(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[DiscoveryRepository]: ...


class Discovery:
    def __init__(self, transaction: DiscoveryTransactions) -> None:
        self.transaction = transaction

    async def jobs(
        self, owner: UUID, filters: JobFilters, page: PageRequest
    ) -> Page[JobView]:
        async with self.transaction() as repo:
            return make_page(await repo.jobs(owner, filters, page), page)

    async def job(self, owner: UUID, id: UUID) -> JobView:
        async with self.transaction() as repo:
            return require_found(await repo.job(owner, id))

    async def progressions(
        self, owner: UUID, page: PageRequest
    ) -> Page[ProgressionView]:
        async with self.transaction() as repo:
            return make_page(await repo.progressions(owner, page), page)

    async def progression(self, owner: UUID, id: UUID) -> ProgressionView:
        async with self.transaction() as repo:
            return require_found(await repo.progression(owner, id))

    async def add_round(self, owner: UUID, draft: NewInterviewRound) -> InterviewRound:
        async with self.transaction() as repo:
            return require_found(await repo.add_round(owner, draft))

    async def rounds(
        self, owner: UUID, job_id: UUID | None, page: PageRequest
    ) -> Page[InterviewRound]:
        async with self.transaction() as repo:
            return make_page(await repo.rounds(owner, job_id, page), page)

    async def round(self, owner: UUID, id: UUID) -> InterviewRound:
        async with self.transaction() as repo:
            return require_found(await repo.round(owner, id))
