from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from app.application.jobs import CreateJob, JobWriter
from app.domain.errors import AuthenticationError, ValidationError
from app.domain.jobs import JobApplication, NewJob
from app.infrastructure.security import SignedTokens


@pytest.mark.parametrize("company", ["  ", "Acme\x00", "x" * 256])
def test_invalid_company(company: str) -> None:
    with pytest.raises(ValidationError):
        NewJob(company, "Engineer")


@pytest.mark.asyncio
async def test_creation_completes_transaction_before_return() -> None:
    owner = uuid4()
    now = datetime(2026, 1, 1, tzinfo=UTC)
    result = JobApplication(uuid4(), "Engineer", "Acme", "Engineer", now, now)
    events: list[str] = []

    class Writer:
        async def add(self, owner_id: UUID, job: NewJob) -> JobApplication:
            assert owner_id == owner
            assert (job.company, job.role, job.name) == ("Acme", "Engineer", "Engineer")
            events.append("write")
            return result

    @asynccontextmanager
    async def transaction() -> AsyncIterator[JobWriter]:
        yield Writer()
        events.append("commit")

    assert await CreateJob(transaction)(owner, NewJob(" Acme ", " Engineer ")) == result
    assert events == ["write", "commit"]


def test_signed_subject_expiry_and_tampering(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.infrastructure.security.time.time", lambda: 1000)
    tokens = SignedTokens(bytes(range(32)))
    owner = uuid4()
    token = tokens.issue(owner)
    assert tokens.subject(token) == owner
    with pytest.raises(AuthenticationError):
        tokens.subject(token.replace(owner.hex, uuid4().hex))
    monkeypatch.setattr("app.infrastructure.security.time.time", lambda: 1900)
    with pytest.raises(AuthenticationError):
        tokens.subject(token)
