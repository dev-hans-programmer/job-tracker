from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from app.domain.errors import ValidationError
from app.domain.jobs import JobStatus, job_text

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100


@dataclass(frozen=True, slots=True)
class PageRequest:
    limit: int = DEFAULT_PAGE_SIZE
    after: UUID | None = None

    def __post_init__(self) -> None:
        if not 1 <= self.limit <= MAX_PAGE_SIZE:
            raise ValidationError()


@dataclass(frozen=True, slots=True)
class JobFilters:
    q: str | None = None
    company: str | None = None
    status: JobStatus | None = None

    def __post_init__(self) -> None:
        if self.q is not None:
            object.__setattr__(self, "q", job_text(self.q))
        if self.company is not None:
            object.__setattr__(self, "company", job_text(self.company))


@dataclass(frozen=True, slots=True)
class JobView:
    id: UUID
    name: str
    company: str | None
    role: str | None
    created_at: datetime
    updated_at: datetime
    salary: Decimal | None
    status: JobStatus


@dataclass(frozen=True, slots=True)
class ProgressionView:
    id: UUID
    name: str
    job_id: UUID | None
    status: JobStatus | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class NewInterviewRound:
    job_id: UUID
    name: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", job_text(self.name))


@dataclass(frozen=True, slots=True)
class InterviewRound:
    id: UUID
    job_id: UUID
    name: str
    created_at: datetime
    updated_at: datetime
