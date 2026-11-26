from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from app.domain.errors import InvalidStateError, ValidationError

JOB_TEXT_LIMIT = 255
MAX_SALARY = Decimal("9999999999.99")
SALARY_UNIT = Decimal("0.01")


class JobStatus(StrEnum):
    APPLIED = "Applied"
    INTERVIEW = "Interview"
    OFFER = "Offer"
    REJECTED = "Rejected"


def validate_transition(current: JobStatus, target: JobStatus) -> None:
    next_status = {
        JobStatus.APPLIED: JobStatus.INTERVIEW,
        JobStatus.INTERVIEW: JobStatus.OFFER,
        JobStatus.OFFER: JobStatus.REJECTED,
    }.get(current)
    if next_status is None or target != next_status:
        raise InvalidStateError()


def job_text(value: str) -> str:
    cleaned = value.strip()
    if not 1 <= len(cleaned) <= JOB_TEXT_LIMIT or not cleaned.isprintable():
        raise ValidationError()
    return cleaned


@dataclass(frozen=True, slots=True)
class NewJob:
    company: str
    role: str
    name: str | None = None
    salary: Decimal | None = None

    def __post_init__(self) -> None:
        company = job_text(self.company)
        role = job_text(self.role)
        name = role if self.name is None else job_text(self.name)
        object.__setattr__(self, "company", company)
        object.__setattr__(self, "role", role)
        object.__setattr__(self, "name", name)
        salary = self.salary
        if salary is not None:
            if not salary.is_finite() or not 0 <= salary <= MAX_SALARY:
                raise ValidationError()
            rounded = salary.quantize(SALARY_UNIT)
            if rounded != salary:
                raise ValidationError()
            object.__setattr__(self, "salary", rounded)


@dataclass(frozen=True, slots=True)
class JobApplication:
    id: UUID
    name: str
    company: str
    role: str
    created_at: datetime
    updated_at: datetime
    salary: Decimal | None = None
    status: JobStatus = JobStatus.APPLIED


@dataclass(frozen=True, slots=True)
class StatusProgression:
    id: UUID
    name: str
    job_id: UUID
    status: JobStatus
    created_at: datetime
    updated_at: datetime
