from unittest.mock import create_autospec
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database.models import (
    JobRecord,
    SpecifiedStatusProgressionRecord,
)
from app.infrastructure.repositories.records import (
    JobRepository,
    SpecifiedStatusProgressionRepository,
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("repository_type", "record_type"),
    [
        (JobRepository, JobRecord),
        (SpecifiedStatusProgressionRepository, SpecifiedStatusProgressionRecord),
    ],
)
async def test_create_flushes_concrete_owned_record_without_committing(
    repository_type: type[JobRepository] | type[SpecifiedStatusProgressionRepository],
    record_type: type[JobRecord] | type[SpecifiedStatusProgressionRecord],
) -> None:
    session = create_autospec(AsyncSession, instance=True)
    owner_id = uuid4()

    record = await repository_type(session).create(owner_id, "Backend role")

    assert isinstance(record, record_type)
    assert record.owner_id == owner_id
    assert record.name == "Backend role"
    session.add.assert_called_once_with(record)
    session.flush.assert_awaited_once_with()
    session.commit.assert_not_awaited()
