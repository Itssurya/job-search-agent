"""create jobs table

Revision ID: 0001_create_jobs_table
Revises:
Create Date: 2026-03-17

"""

from alembic import op
import sqlalchemy as sa


revision = "0001_create_jobs_table"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "jobs",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("company", sa.Text(), nullable=True),
        sa.Column("location", sa.Text(), nullable=True),
        sa.Column("link", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("applied", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("date_found", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_jobs_link", "jobs", ["link"], unique=True)
    op.create_index("ix_jobs_applied", "jobs", ["applied"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_jobs_applied", table_name="jobs")
    op.drop_index("ix_jobs_link", table_name="jobs")
    op.drop_table("jobs")

