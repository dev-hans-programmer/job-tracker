"""Persistence records for users, applications, progressions, and interviews."""

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Record:
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class UserRecord(Record, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(Text, deferred=True)


class OwnedRecord(Record):
    owner_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(255))


class JobRecord(OwnedRecord, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(
            "(company IS NULL) = (role IS NULL)", name="ck_jobs_company_role_pair"
        ),
        CheckConstraint(
            "length(btrim(company)) > 0 AND length(btrim(role)) > 0",
            name="ck_jobs_company_role_nonblank",
        ),
        CheckConstraint(
            "salary BETWEEN 0 AND 9999999999.99", name="ck_jobs_salary_range"
        ),
        CheckConstraint(
            "status IN ('Applied', 'Interview', 'Offer', 'Rejected')",
            name="ck_jobs_status",
        ),
        Index("ix_jobs_owner_id_id", "owner_id", "id"),
        Index("ix_jobs_owner_status_id", "owner_id", "status", "id"),
    )

    company: Mapped[str | None] = mapped_column(String(255))
    role: Mapped[str | None] = mapped_column(String(255))
    salary: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    status: Mapped[str] = mapped_column(String(9), server_default="Applied")


class SpecifiedStatusProgressionRecord(OwnedRecord, Base):
    __tablename__ = "specified_status_progressions"
    __table_args__ = (
        CheckConstraint(
            "job_id IS NULL OR name IN ('Interview', 'Offer', 'Rejected')",
            name="ck_progressions_linked_status",
        ),
        Index("ix_progressions_owner_id_id", "owner_id", "id"),
    )

    job_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("jobs.id", name="fk_progressions_job", ondelete="CASCADE"),
        index=True,
    )


class InterviewRoundRecord(Record, Base):
    __tablename__ = "interview_rounds"
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="ck_interview_rounds_name"),
        Index("ix_interview_rounds_job_id_id", "job_id", "id"),
    )

    job_id: Mapped[UUID] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255))
