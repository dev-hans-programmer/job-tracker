from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

import pytest

from app.application.dashboard import DashboardReader, GetDashboard
from app.domain.dashboard import ApplicationStatistics
from app.domain.jobs import JobStatus


@pytest.mark.asyncio
async def test_dashboard_scopes_read_and_zero_fills_missing_statuses() -> None:
    owner = UUID(int=1)
    events: list[str] = []

    class Reader:
        async def status_counts(self, owner_id: UUID) -> dict[JobStatus, int]:
            assert owner_id == owner
            events.append("read")
            return {JobStatus.APPLIED: 2, JobStatus.REJECTED: 1}

    @asynccontextmanager
    async def transaction() -> AsyncIterator[DashboardReader]:
        events.append("enter")
        try:
            yield Reader()
        finally:
            events.append("exit")

    result = await GetDashboard(transaction)(owner)
    assert result == ApplicationStatistics(2, 0, 0, 1)
    assert result.total == 3
    assert events == ["enter", "read", "exit"]
