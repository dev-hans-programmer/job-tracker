from collections.abc import Mapping
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from app.domain.dashboard import ApplicationStatistics
from app.domain.jobs import JobStatus


class DashboardReader(Protocol):
    async def status_counts(self, owner_id: UUID) -> Mapping[JobStatus, int]: ...


class DashboardTransactions(Protocol):
    def __call__(self) -> AbstractAsyncContextManager[DashboardReader]: ...


class GetDashboard:
    def __init__(self, transaction: DashboardTransactions) -> None:
        self.transaction = transaction

    async def __call__(self, owner_id: UUID) -> ApplicationStatistics:
        async with self.transaction() as reader:
            counts = await reader.status_counts(owner_id)
        return ApplicationStatistics.from_counts(counts)
