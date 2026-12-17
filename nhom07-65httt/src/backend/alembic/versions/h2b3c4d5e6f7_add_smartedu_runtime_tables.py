"""Add SmartEdu runtime tables for learning profiles, events, course reviews, and crawl batches.

Revision ID: h2b3c4d5e6f7
Revises: f1e2d3c4b5a6
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "h2b3c4d5e6f7"
down_revision: Union[str, Sequence[str], None] = "f1e2d3c4b5a6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "student_learning_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("career_goal", sa.String(length=255), nullable=True),
        sa.Column("skills_json", sa.JSON(), nullable=False),
        sa.Column("level", sa.String(length=50), nullable=False, server_default="beginner"),
        sa.Column("max_budget", sa.Integer(), nullable=True),
        sa.Column("hours_per_week", sa.Integer(), nullable=True),
        sa.Column("intake_result_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index(
        "ix_student_learning_profiles_user_id",
        "student_learning_profiles",
        ["user_id"],
        unique=True,
    )

    op.create_table(
        "learning_events",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("course_id", sa.String(length=128), nullable=False),
        sa.Column("lesson_id", sa.String(length=128), nullable=True),
        sa.Column("run_id", sa.String(length=128), nullable=True),
        sa.Column("rank", sa.Integer(), nullable=True),
        sa.Column("model_version", sa.String(length=64), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_events_user_id", "learning_events", ["user_id"])
    op.create_index("ix_learning_events_event_type", "learning_events", ["event_type"])
    op.create_index("ix_learning_events_course_id", "learning_events", ["course_id"])
    op.create_index("ix_learning_events_occurred_at", "learning_events", ["occurred_at"])

    op.create_table(
        "course_review_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("reviewer_id", sa.Uuid(), nullable=True),
        sa.Column("reviewer_name", sa.String(length=255), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewer_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_course_review_logs_course_id", "course_review_logs", ["course_id"])
    op.create_index("ix_course_review_logs_created_at", "course_review_logs", ["created_at"])

    op.create_table(
        "crawl_batches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("batch_code", sa.String(length=128), nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="staging"),
        sa.Column("total_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("clean_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("flagged_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dataset_version", sa.String(length=64), nullable=True),
        sa.Column("reviewed_by", sa.String(length=255), nullable=True),
        sa.Column("published_by", sa.String(length=255), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("records_json", sa.JSON(), nullable=False),
        sa.Column("crawled_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("batch_code"),
    )
    op.create_index("ix_crawl_batches_batch_code", "crawl_batches", ["batch_code"], unique=True)
    op.create_index("ix_crawl_batches_status", "crawl_batches", ["status"])


def downgrade() -> None:
    op.drop_table("crawl_batches")
    op.drop_table("course_review_logs")
    op.drop_table("learning_events")
    op.drop_table("student_learning_profiles")
