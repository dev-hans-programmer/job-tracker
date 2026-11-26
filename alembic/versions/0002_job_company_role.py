"""Persist company and role without inventing values for existing jobs."""

import sqlalchemy as sa

from alembic import op

revision = "0002_job_company_role"
down_revision = "0001_platform_records"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("jobs", sa.Column("company", sa.String(255), nullable=True))
    op.add_column("jobs", sa.Column("role", sa.String(255), nullable=True))
    op.create_check_constraint(
        "ck_jobs_company_role_pair", "jobs", "(company IS NULL) = (role IS NULL)"
    )
    op.create_check_constraint(
        "ck_jobs_company_role_nonblank",
        "jobs",
        "length(btrim(company)) > 0 AND length(btrim(role)) > 0",
    )


def downgrade() -> None:
    op.drop_constraint("ck_jobs_company_role_nonblank", "jobs", type_="check")
    op.drop_constraint("ck_jobs_company_role_pair", "jobs", type_="check")
    op.drop_column("jobs", "role")
    op.drop_column("jobs", "company")
