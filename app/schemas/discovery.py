from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.domain.jobs import JOB_TEXT_LIMIT, JobStatus


class TrackingJobApplicationsCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    name: Annotated[str, Field(min_length=1, max_length=JOB_TEXT_LIMIT)]


class RecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    created_at: datetime
    updated_at: datetime


class JobRead(RecordResponse):
    company: str | None
    role: str | None
    salary: Decimal | None
    status: JobStatus


class ProgressionRead(RecordResponse):
    job_id: UUID | None
    status: JobStatus | None


class TrackingJobApplications(RecordResponse):
    job_id: UUID
