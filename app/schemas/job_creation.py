from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.domain.jobs import JOB_TEXT_LIMIT, MAX_SALARY, JobStatus

JobText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=JOB_TEXT_LIMIT),
]
Salary = Annotated[
    Decimal,
    Field(
        ge=0,
        le=MAX_SALARY,
        max_digits=12,
        decimal_places=2,
        description="Optional exact salary amount, with at most two decimal places.",
    ),
]


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company: JobText
    role: JobText
    name: JobText | None = None
    salary: Salary | None = None


class Job(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    company: str
    role: str
    created_at: datetime
    updated_at: datetime
    salary: Decimal | None
    status: JobStatus = Field(
        description="Current status. New applications start Applied."
    )


class SpecifiedStatusProgressionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    status: JobStatus = Field(
        description="The next status, not an arbitrary replacement."
    )


class SpecifiedStatusProgression(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    job_id: UUID
    status: JobStatus
    created_at: datetime
    updated_at: datetime
