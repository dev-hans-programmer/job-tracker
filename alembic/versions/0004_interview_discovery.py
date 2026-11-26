"""Store interview rounds and index owner-scoped keyset queries."""

import sqlalchemy as sa

from alembic import op

revision = "0004_interview_discovery"
down_revision = "0003_job_salary_status"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "interview_rounds",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "job_id",
            sa.Uuid(),
            sa.ForeignKey("jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_interview_rounds_name"),
    )
    op.create_index(
        "ix_interview_rounds_job_id_id", "interview_rounds", ["job_id", "id"]
    )
    op.create_index("ix_jobs_owner_id_id", "jobs", ["owner_id", "id"])
    op.create_index("ix_jobs_owner_status_id", "jobs", ["owner_id", "status", "id"])
    op.create_index(
        "ix_progressions_owner_id_id",
        "specified_status_progressions",
        ["owner_id", "id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_progressions_owner_id_id", table_name="specified_status_progressions"
    )
    op.drop_index("ix_jobs_owner_status_id", table_name="jobs")
    op.drop_index("ix_jobs_owner_id_id", table_name="jobs")
    op.drop_table("interview_rounds")
