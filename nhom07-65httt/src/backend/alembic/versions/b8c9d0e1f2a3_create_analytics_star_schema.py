"""Create analytics star schema with shared dimensions and four isolated facts.

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 0. Ensure schema exists
    op.execute("CREATE SCHEMA IF NOT EXISTS analytics")

    # 1. DimDate
    op.create_table(
        "dim_date",
        sa.Column("date_key", sa.Integer(), nullable=False),
        sa.Column("calendar_date", sa.Date(), nullable=False),
        sa.Column("day_of_month", sa.Integer(), nullable=False),
        sa.Column("day_of_week", sa.Integer(), nullable=False),
        sa.Column("day_name", sa.String(length=16), nullable=False),
        sa.Column("day_of_year", sa.Integer(), nullable=False),
        sa.Column("week_of_year", sa.Integer(), nullable=False),
        sa.Column("month_number", sa.Integer(), nullable=False),
        sa.Column("month_name", sa.String(length=16), nullable=False),
        sa.Column("quarter_number", sa.Integer(), nullable=False),
        sa.Column("year_number", sa.Integer(), nullable=False),
        sa.Column("is_weekend", sa.Boolean(), nullable=False),
        sa.Column("is_month_end", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint("date_key BETWEEN 20000101 AND 20991231", name="ck_dim_date_key_range"),
        sa.PrimaryKeyConstraint("date_key"),
        sa.UniqueConstraint("calendar_date"),
        schema="analytics",
    )
    op.create_index(
        "idx_dim_date_calendar",
        "dim_date",
        ["calendar_date"],
        schema="analytics",
    )
    op.create_index(
        "idx_dim_date_year_month",
        "dim_date",
        ["year_number", "month_number"],
        schema="analytics",
    )

    # 2. DimStudent (Anonymized PII)
    op.create_table(
        "dim_student",
        sa.Column("student_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("student_hash", sa.String(length=64), nullable=False),
        sa.Column("privacy_cohort", sa.String(length=64), nullable=True),
        sa.Column("registration_date_key", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["registration_date_key"],
            ["analytics.dim_date.date_key"],
        ),
        sa.PrimaryKeyConstraint("student_key"),
        sa.UniqueConstraint("student_hash"),
        schema="analytics",
    )
    op.create_index(
        "idx_dim_student_cohort",
        "dim_student",
        ["privacy_cohort"],
        schema="analytics",
    )

    # 3. DimCourse (SCD Type 2)
    op.create_table(
        "dim_course",
        sa.Column("course_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("course_natural_key", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("offer_type", sa.String(length=32), server_default="INTERNAL", nullable=False),
        sa.Column("approval_status", sa.String(length=32), server_default="approved", nullable=False),
        sa.Column("source_name", sa.String(length=64), server_default="SmartEdu", nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=True),
        sa.Column("level", sa.String(length=32), nullable=True),
        sa.Column("language", sa.String(length=16), nullable=True),
        sa.Column("price_amount_minor", sa.BigInteger(), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("required_hours_per_week", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_current", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.CheckConstraint("offer_type IN ('INTERNAL', 'EXTERNAL_REFERENCE')", name="ck_dim_course_offer_type"),
        sa.CheckConstraint(
            "approval_status IN ('draft', 'pending_review', 'approved', 'rejected')",
            name="ck_dim_course_approval",
        ),
        sa.CheckConstraint(
            "level IS NULL OR level IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED', 'ALL_LEVELS')",
            name="ck_dim_course_level",
        ),
        sa.PrimaryKeyConstraint("course_key"),
        sa.UniqueConstraint("course_natural_key", "effective_from", name="uq_dim_course_version"),
        schema="analytics",
    )
    op.create_index(
        "idx_dim_course_natural_current",
        "dim_course",
        ["course_natural_key", "is_current"],
        schema="analytics",
    )
    op.create_index(
        "idx_dim_course_source_approval",
        "dim_course",
        ["source_name", "approval_status"],
        schema="analytics",
    )

    # 4. DimCategory
    op.create_table(
        "dim_category",
        sa.Column("category_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("category_natural_key", sa.String(length=128), nullable=False),
        sa.Column("category_name", sa.String(length=128), nullable=False),
        sa.Column("category_slug", sa.String(length=128), nullable=True),
        sa.Column("parent_category_key", sa.BigInteger(), nullable=True),
        sa.Column("category_level", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.ForeignKeyConstraint(
            ["parent_category_key"],
            ["analytics.dim_category.category_key"],
        ),
        sa.PrimaryKeyConstraint("category_key"),
        sa.UniqueConstraint("category_natural_key"),
        schema="analytics",
    )
    op.create_index(
        "idx_dim_category_parent",
        "dim_category",
        ["parent_category_key"],
        schema="analytics",
    )

    # 5. DimModel
    op.create_table(
        "dim_model",
        sa.Column("model_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("model_name", sa.String(length=32), nullable=False),
        sa.Column("model_version", sa.String(length=128), nullable=False),
        sa.Column("embedding_model_version", sa.String(length=128), nullable=True),
        sa.Column("score_scale", sa.String(length=32), server_default="0-100", nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("model_key"),
        sa.UniqueConstraint("model_name", "model_version", name="uq_dim_model_name_version"),
        schema="analytics",
    )

    # 6. DimDatasetVersion
    op.create_table(
        "dim_dataset_version",
        sa.Column("dataset_version_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("version", sa.String(length=128), nullable=False),
        sa.Column("schema_version", sa.String(length=32), server_default="1.0", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="published", nullable=False),
        sa.Column("record_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('draft', 'published', 'retired')", name="ck_dim_dataset_version_status"),
        sa.PrimaryKeyConstraint("dataset_version_key"),
        sa.UniqueConstraint("version"),
        schema="analytics",
    )

    # 7. BridgeCourseCategory
    op.create_table(
        "bridge_course_category",
        sa.Column("course_key", sa.BigInteger(), nullable=False),
        sa.Column("category_key", sa.BigInteger(), nullable=False),
        sa.Column("is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.ForeignKeyConstraint(
            ["course_key"],
            ["analytics.dim_course.course_key"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["category_key"],
            ["analytics.dim_category.category_key"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("course_key", "category_key"),
        schema="analytics",
    )
    op.create_index(
        "idx_bridge_course_cat_category",
        "bridge_course_category",
        ["category_key"],
        schema="analytics",
    )

    # 8. FactCashTransaction (Grain: 1 khoản thu/hoàn tiền theo dòng đơn/giao dịch)
    op.create_table(
        "fact_cash_transaction",
        sa.Column("cash_transaction_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("date_key", sa.Integer(), nullable=False),
        sa.Column("student_key", sa.BigInteger(), nullable=False),
        sa.Column("course_key", sa.BigInteger(), nullable=False),
        sa.Column("source_transaction_line_key", sa.String(length=128), nullable=False),
        sa.Column("transaction_type", sa.String(length=32), nullable=False),
        sa.Column("signed_amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency_code", sa.String(length=3), server_default="VND", nullable=False),
        sa.Column("environment", sa.String(length=16), server_default="SANDBOX", nullable=False),
        sa.Column("payment_method", sa.String(length=32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("transaction_type IN ('PAYMENT', 'REFUND')", name="ck_fact_cash_type"),
        sa.CheckConstraint(
            "(transaction_type = 'PAYMENT' AND signed_amount_minor > 0) OR "
            "(transaction_type = 'REFUND' AND signed_amount_minor < 0)",
            name="ck_fact_cash_amount_sign",
        ),
        sa.CheckConstraint("environment IN ('REAL', 'SANDBOX', 'DEMO')", name="ck_fact_cash_env"),
        sa.ForeignKeyConstraint(["date_key"], ["analytics.dim_date.date_key"]),
        sa.ForeignKeyConstraint(["student_key"], ["analytics.dim_student.student_key"]),
        sa.ForeignKeyConstraint(["course_key"], ["analytics.dim_course.course_key"]),
        sa.PrimaryKeyConstraint("cash_transaction_key"),
        sa.UniqueConstraint("source_transaction_line_key"),
        schema="analytics",
    )
    op.create_index("idx_fact_cash_date", "fact_cash_transaction", ["date_key"], schema="analytics")
    op.create_index("idx_fact_cash_course", "fact_cash_transaction", ["course_key"], schema="analytics")
    op.create_index("idx_fact_cash_student", "fact_cash_transaction", ["student_key"], schema="analytics")
    op.create_index("idx_fact_cash_env", "fact_cash_transaction", ["environment"], schema="analytics")

    # 9. FactEnrollment (Grain: 1 lượt ghi danh vào 1 khóa học - KHÔNG CHỨA DOANH THU)
    op.create_table(
        "fact_enrollment",
        sa.Column("enrollment_fact_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("date_key", sa.Integer(), nullable=False),
        sa.Column("student_key", sa.BigInteger(), nullable=False),
        sa.Column("course_key", sa.BigInteger(), nullable=False),
        sa.Column("completed_date_key", sa.Integer(), nullable=True),
        sa.Column("source_enrollment_key", sa.String(length=128), nullable=False),
        sa.Column("enrollment_status", sa.String(length=32), server_default="active", nullable=False),
        sa.Column("progress_pct", sa.Numeric(precision=5, scale=2), server_default="0.0", nullable=False),
        sa.Column("enrolled_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("environment", sa.String(length=16), server_default="SANDBOX", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("enrolled_count = 1", name="ck_fact_enrollment_count"),
        sa.CheckConstraint("progress_pct >= 0 AND progress_pct <= 100", name="ck_fact_enrollment_progress"),
        sa.CheckConstraint(
            "enrollment_status IN ('active', 'completed', 'cancelled')",
            name="ck_fact_enrollment_status",
        ),
        sa.CheckConstraint("environment IN ('REAL', 'SANDBOX', 'DEMO')", name="ck_fact_enrollment_env"),
        sa.ForeignKeyConstraint(["date_key"], ["analytics.dim_date.date_key"]),
        sa.ForeignKeyConstraint(["student_key"], ["analytics.dim_student.student_key"]),
        sa.ForeignKeyConstraint(["course_key"], ["analytics.dim_course.course_key"]),
        sa.ForeignKeyConstraint(["completed_date_key"], ["analytics.dim_date.date_key"]),
        sa.PrimaryKeyConstraint("enrollment_fact_key"),
        sa.UniqueConstraint("source_enrollment_key"),
        schema="analytics",
    )
    op.create_index("idx_fact_enrollment_date", "fact_enrollment", ["date_key"], schema="analytics")
    op.create_index("idx_fact_enrollment_course", "fact_enrollment", ["course_key"], schema="analytics")
    op.create_index("idx_fact_enrollment_student", "fact_enrollment", ["student_key"], schema="analytics")
    op.create_index("idx_fact_enrollment_status", "fact_enrollment", ["enrollment_status"], schema="analytics")

    # 10. FactLearningDaily (Grain: 1 học viên x 1 ghi danh/khóa học x 1 ngày hoạt động)
    op.create_table(
        "fact_learning_daily",
        sa.Column("learning_daily_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("date_key", sa.Integer(), nullable=False),
        sa.Column("student_key", sa.BigInteger(), nullable=False),
        sa.Column("course_key", sa.BigInteger(), nullable=False),
        sa.Column("source_enrollment_key", sa.String(length=128), nullable=False),
        sa.Column("learning_minutes", sa.Numeric(precision=8, scale=2), server_default="0.0", nullable=False),
        sa.Column("lessons_completed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("materials_completed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("quiz_attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("quiz_score_sum", sa.Numeric(precision=10, scale=2), server_default="0.0", nullable=False),
        sa.Column("quiz_score_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("learning_minutes >= 0", name="ck_fact_learning_minutes"),
        sa.CheckConstraint("lessons_completed >= 0", name="ck_fact_learning_lessons"),
        sa.CheckConstraint("materials_completed >= 0", name="ck_fact_learning_materials"),
        sa.CheckConstraint(
            "quiz_attempt_count >= 0 AND quiz_score_count >= 0",
            name="ck_fact_learning_quiz_counts",
        ),
        sa.CheckConstraint("quiz_score_sum >= 0", name="ck_fact_learning_quiz_scores"),
        sa.ForeignKeyConstraint(["date_key"], ["analytics.dim_date.date_key"]),
        sa.ForeignKeyConstraint(["student_key"], ["analytics.dim_student.student_key"]),
        sa.ForeignKeyConstraint(["course_key"], ["analytics.dim_course.course_key"]),
        sa.PrimaryKeyConstraint("learning_daily_key"),
        sa.UniqueConstraint("source_enrollment_key", "date_key", name="uq_fact_learning_grain"),
        schema="analytics",
    )
    op.create_index("idx_fact_learning_date", "fact_learning_daily", ["date_key"], schema="analytics")
    op.create_index("idx_fact_learning_course", "fact_learning_daily", ["course_key"], schema="analytics")
    op.create_index("idx_fact_learning_student", "fact_learning_daily", ["student_key"], schema="analytics")

    # 11. FactRecommendationEvent (Grain: 1 lượt gợi ý - khóa học hiển thị trong 1 request/run)
    op.create_table(
        "fact_recommendation_event",
        sa.Column("recommendation_event_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("date_key", sa.Integer(), nullable=False),
        sa.Column("student_key", sa.BigInteger(), nullable=False),
        sa.Column("course_key", sa.BigInteger(), nullable=False),
        sa.Column("model_key", sa.BigInteger(), nullable=False),
        sa.Column("dataset_version_key", sa.BigInteger(), nullable=True),
        sa.Column("source_recommendation_item_key", sa.String(length=128), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column("rank_position", sa.Integer(), nullable=False),
        sa.Column("score", sa.Numeric(precision=8, scale=4), nullable=False),
        sa.Column("score_scale", sa.String(length=32), server_default="0-100", nullable=False),
        sa.Column("score_component_s", sa.Numeric(precision=6, scale=4), nullable=True),
        sa.Column("score_component_g", sa.Numeric(precision=6, scale=4), nullable=True),
        sa.Column("score_component_l", sa.Numeric(precision=6, scale=4), nullable=True),
        sa.Column("impression_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("click_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("enrollment_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("rank_position >= 1", name="ck_fact_rec_rank"),
        sa.CheckConstraint("impression_count IN (0, 1)", name="ck_fact_rec_impression"),
        sa.CheckConstraint("click_count IN (0, 1)", name="ck_fact_rec_click"),
        sa.CheckConstraint("enrollment_count IN (0, 1)", name="ck_fact_rec_enrollment"),
        sa.CheckConstraint(
            "(score_component_s IS NULL OR (score_component_s >= 0 AND score_component_s <= 1)) AND "
            "(score_component_g IS NULL OR (score_component_g >= 0 AND score_component_g <= 1)) AND "
            "(score_component_l IS NULL OR (score_component_l >= 0 AND score_component_l <= 1))",
            name="ck_fact_rec_components",
        ),
        sa.ForeignKeyConstraint(["date_key"], ["analytics.dim_date.date_key"]),
        sa.ForeignKeyConstraint(["student_key"], ["analytics.dim_student.student_key"]),
        sa.ForeignKeyConstraint(["course_key"], ["analytics.dim_course.course_key"]),
        sa.ForeignKeyConstraint(["model_key"], ["analytics.dim_model.model_key"]),
        sa.ForeignKeyConstraint(["dataset_version_key"], ["analytics.dim_dataset_version.dataset_version_key"]),
        sa.PrimaryKeyConstraint("recommendation_event_key"),
        sa.UniqueConstraint("source_recommendation_item_key"),
        schema="analytics",
    )
    op.create_index("idx_fact_rec_date", "fact_recommendation_event", ["date_key"], schema="analytics")
    op.create_index("idx_fact_rec_course", "fact_recommendation_event", ["course_key"], schema="analytics")
    op.create_index("idx_fact_rec_model", "fact_recommendation_event", ["model_key"], schema="analytics")
    op.create_index("idx_fact_rec_student", "fact_recommendation_event", ["student_key"], schema="analytics")
    op.create_index("idx_fact_rec_request", "fact_recommendation_event", ["request_id"], schema="analytics")

    # 12. EtlBatchLog
    op.create_table(
        "etl_batch_logs",
        sa.Column("batch_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("batch_uuid", sa.String(length=64), nullable=False),
        sa.Column("source_name", sa.String(length=64), nullable=False),
        sa.Column("dataset_version", sa.String(length=128), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), server_default="running", nullable=False),
        sa.Column("rows_read", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rows_inserted", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rows_updated", sa.Integer(), server_default="0", nullable=False),
        sa.Column("rows_rejected", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.CheckConstraint("status IN ('running', 'success', 'failed')", name="ck_etl_batch_status"),
        sa.PrimaryKeyConstraint("batch_id"),
        sa.UniqueConstraint("batch_uuid"),
        schema="analytics",
    )


def downgrade() -> None:
    # Drop in reverse dependency order
    op.drop_table("etl_batch_logs", schema="analytics")
    op.drop_table("fact_recommendation_event", schema="analytics")
    op.drop_table("fact_learning_daily", schema="analytics")
    op.drop_table("fact_enrollment", schema="analytics")
    op.drop_table("fact_cash_transaction", schema="analytics")
    op.drop_table("bridge_course_category", schema="analytics")
    op.drop_table("dim_dataset_version", schema="analytics")
    op.drop_table("dim_model", schema="analytics")
    op.drop_table("dim_category", schema="analytics")
    op.drop_table("dim_course", schema="analytics")
    op.drop_table("dim_student", schema="analytics")
    op.drop_table("dim_date", schema="analytics")
    op.execute("DROP SCHEMA IF EXISTS analytics CASCADE")
