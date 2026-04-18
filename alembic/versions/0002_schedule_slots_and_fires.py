"""schedule slots + scheduler fires

Revision ID: 0002_schedule_slots
Revises: 0001_create_jobs_table
Create Date: 2026-04-18

"""

from alembic import op
import sqlalchemy as sa


revision = "0002_schedule_slots"
down_revision = "0001_create_jobs_table"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "schedule_slots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("hour", sa.Integer(), nullable=False),
        sa.Column("minute", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("label", sa.Text(), nullable=True),
    )
    op.create_table(
        "scheduler_fires",
        sa.Column("minute_bucket", sa.String(length=32), primary_key=True, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
    )
    op.execute(
        """
        INSERT INTO schedule_slots (hour, minute, enabled, label) VALUES
        (9, 0, true, 'Morning'),
        (18, 0, true, 'Evening');
        """
    )


def downgrade() -> None:
    op.drop_table("scheduler_fires")
    op.drop_table("schedule_slots")
