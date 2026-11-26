"""Add job salary and current status, and link status progression records."""

import sqlalchemy as sa

from alembic import op

revision = "0003_job_salary_status"
down_revision = "0002_job_company_role"
branch_labels = None
depends_on = None

PROGRESSIONS = "specified_status_progressions"


def upgrade() -> None:
    op.add_column("jobs", sa.Column("salary", sa.Numeric(12, 2), nullable=True))
    op.add_column(
        "jobs",
        sa.Column("status", sa.String(9), nullable=False, server_default="Applied"),
    )
    op.create_check_constraint(
        "ck_jobs_salary_range", "jobs", "salary BETWEEN 0 AND 9999999999.99"
    )
    op.create_check_constraint(
        "ck_jobs_status",
        "jobs",
        "status IN ('Applied', 'Interview', 'Offer', 'Rejected')",
    )
    op.add_column(PROGRESSIONS, sa.Column("job_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_progressions_job",
        PROGRESSIONS,
        "jobs",
        ["job_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_specified_status_progressions_job_id", PROGRESSIONS, ["job_id"])
    op.create_check_constraint(
        "ck_progressions_linked_status",
        PROGRESSIONS,
        "job_id IS NULL OR name IN ('Interview', 'Offer', 'Rejected')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_progressions_linked_status", PROGRESSIONS, type_="check")
    op.drop_index("ix_specified_status_progressions_job_id", table_name=PROGRESSIONS)
    op.drop_constraint("fk_progressions_job", PROGRESSIONS, type_="foreignkey")
    op.drop_column(PROGRESSIONS, "job_id")
    op.drop_constraint("ck_jobs_status", "jobs", type_="check")
    op.drop_constraint("ck_jobs_salary_range", "jobs", type_="check")
    op.drop_column("jobs", "status")
    op.drop_column("jobs", "salary")
