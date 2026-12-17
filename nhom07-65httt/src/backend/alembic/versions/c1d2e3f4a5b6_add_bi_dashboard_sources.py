"""Add source facts and safe metric views for the Superset BI dashboards."""

from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "c1d2e3f4a5b6"
down_revision: Union[str, Sequence[str], None] = "b8c9d0e1f2a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "dim_course",
        sa.Column("environment", sa.String(length=16), server_default="DEMO", nullable=False),
        schema="analytics",
    )
    op.add_column(
        "dim_course",
        sa.Column("description_present", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        schema="analytics",
    )
    op.create_check_constraint(
        "ck_dim_course_environment",
        "dim_course",
        "environment IN ('REAL', 'SANDBOX', 'DEMO')",
        schema="analytics",
    )

    op.add_column(
        "fact_recommendation_event",
        sa.Column("environment", sa.String(length=16), server_default="DEMO", nullable=False),
        schema="analytics",
    )
    op.create_check_constraint(
        "ck_fact_rec_env",
        "fact_recommendation_event",
        "environment IN ('REAL', 'SANDBOX', 'DEMO')",
        schema="analytics",
    )
    op.add_column(
        "etl_batch_logs",
        sa.Column("environment", sa.String(length=16), server_default="SANDBOX", nullable=False),
        schema="analytics",
    )
    op.create_check_constraint(
        "ck_etl_batch_env",
        "etl_batch_logs",
        "environment IN ('REAL', 'SANDBOX', 'DEMO')",
        schema="analytics",
    )

    op.create_table(
        "dim_skill",
        sa.Column("skill_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("skill_natural_key", sa.String(length=128), nullable=False),
        sa.Column("skill_name", sa.String(length=128), nullable=False),
        sa.PrimaryKeyConstraint("skill_key"),
        sa.UniqueConstraint("skill_natural_key"),
        schema="analytics",
    )
    op.create_table(
        "bridge_course_skill",
        sa.Column("course_key", sa.BigInteger(), nullable=False),
        sa.Column("skill_key", sa.BigInteger(), nullable=False),
        sa.Column("source_kind", sa.String(length=16), nullable=False),
        sa.Column("is_verified", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint(
            "source_kind IN ('DIRECT', 'INFERRED', 'REVIEWED')",
            name="ck_bridge_course_skill_source",
        ),
        sa.ForeignKeyConstraint(
            ["course_key"],
            ["analytics.dim_course.course_key"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["skill_key"],
            ["analytics.dim_skill.skill_key"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("course_key", "skill_key"),
        schema="analytics",
    )
    op.create_index(
        "idx_bridge_course_skill_skill",
        "bridge_course_skill",
        ["skill_key"],
        schema="analytics",
    )

    op.create_table(
        "fact_course_view_event",
        sa.Column("course_view_event_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("date_key", sa.Integer(), nullable=False),
        sa.Column("course_key", sa.BigInteger(), nullable=False),
        sa.Column("student_key", sa.BigInteger(), nullable=True),
        sa.Column("source_view_event_key", sa.String(length=128), nullable=False),
        sa.Column("environment", sa.String(length=16), server_default="DEMO", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "environment IN ('REAL', 'SANDBOX', 'DEMO')",
            name="ck_fact_course_view_env",
        ),
        sa.ForeignKeyConstraint(["date_key"], ["analytics.dim_date.date_key"]),
        sa.ForeignKeyConstraint(["course_key"], ["analytics.dim_course.course_key"]),
        sa.ForeignKeyConstraint(["student_key"], ["analytics.dim_student.student_key"]),
        sa.PrimaryKeyConstraint("course_view_event_key"),
        sa.UniqueConstraint("source_view_event_key"),
        schema="analytics",
    )
    op.create_index(
        "idx_fact_course_view_date_course",
        "fact_course_view_event",
        ["date_key", "course_key"],
        schema="analytics",
    )
    op.create_index(
        "idx_fact_course_view_student_course",
        "fact_course_view_event",
        ["student_key", "course_key"],
        schema="analytics",
    )

    op.create_table(
        "fact_model_evaluation",
        sa.Column("model_evaluation_key", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("source_evaluation_key", sa.String(length=128), nullable=False),
        sa.Column("date_key", sa.Integer(), nullable=False),
        sa.Column("model_key", sa.BigInteger(), nullable=False),
        sa.Column("dataset_version_key", sa.BigInteger(), nullable=True),
        sa.Column("course_key", sa.BigInteger(), nullable=True),
        sa.Column("category_key", sa.BigInteger(), nullable=True),
        sa.Column("source_name", sa.String(length=64), nullable=False),
        sa.Column("environment", sa.String(length=16), server_default="DEMO", nullable=False),
        sa.Column("ndcg_at_5", sa.Numeric(precision=8, scale=6), nullable=True),
        sa.Column("evaluated_profile_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "environment IN ('REAL', 'SANDBOX', 'DEMO')",
            name="ck_fact_model_evaluation_env",
        ),
        sa.CheckConstraint(
            "ndcg_at_5 IS NULL OR (ndcg_at_5 >= 0 AND ndcg_at_5 <= 1)",
            name="ck_fact_model_evaluation_ndcg",
        ),
        sa.CheckConstraint(
            "(evaluated_profile_count = 0 AND ndcg_at_5 IS NULL) OR "
            "(evaluated_profile_count > 0 AND ndcg_at_5 IS NOT NULL)",
            name="ck_fact_model_evaluation_sample",
        ),
        sa.ForeignKeyConstraint(["date_key"], ["analytics.dim_date.date_key"]),
        sa.ForeignKeyConstraint(["model_key"], ["analytics.dim_model.model_key"]),
        sa.ForeignKeyConstraint(
            ["dataset_version_key"],
            ["analytics.dim_dataset_version.dataset_version_key"],
        ),
        sa.ForeignKeyConstraint(["course_key"], ["analytics.dim_course.course_key"]),
        sa.ForeignKeyConstraint(["category_key"], ["analytics.dim_category.category_key"]),
        sa.PrimaryKeyConstraint("model_evaluation_key"),
        sa.UniqueConstraint("source_evaluation_key"),
        schema="analytics",
    )
    op.create_index(
        "idx_fact_model_evaluation_date_model",
        "fact_model_evaluation",
        ["date_key", "model_key"],
        schema="analytics",
    )

    sql_path = Path(__file__).resolve().parents[1] / "sql" / "bi_dashboard_views.sql"
    view_sql = sql_path.read_text(encoding="utf-8")
    for statement in view_sql.split(";\n"):
        statement = statement.strip()
        if statement:
            op.execute(statement)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d3_ndcg_at_5")
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d3_recommendation_ctr")
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d3_learning_summary")
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d2_conversion_7d")
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d2_cash_summary")
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d1_batch_quality")
    op.execute("DROP VIEW IF EXISTS analytics.v_bi_d1_dataset_supply")

    op.drop_index(
        "idx_fact_model_evaluation_date_model",
        table_name="fact_model_evaluation",
        schema="analytics",
    )
    op.drop_table("fact_model_evaluation", schema="analytics")
    op.drop_index(
        "idx_fact_course_view_student_course",
        table_name="fact_course_view_event",
        schema="analytics",
    )
    op.drop_index(
        "idx_fact_course_view_date_course",
        table_name="fact_course_view_event",
        schema="analytics",
    )
    op.drop_table("fact_course_view_event", schema="analytics")
    op.drop_index(
        "idx_bridge_course_skill_skill",
        table_name="bridge_course_skill",
        schema="analytics",
    )
    op.drop_table("bridge_course_skill", schema="analytics")
    op.drop_table("dim_skill", schema="analytics")

    op.drop_constraint("ck_etl_batch_env", "etl_batch_logs", schema="analytics", type_="check")
    op.drop_column("etl_batch_logs", "environment", schema="analytics")
    op.drop_constraint("ck_fact_rec_env", "fact_recommendation_event", schema="analytics", type_="check")
    op.drop_column("fact_recommendation_event", "environment", schema="analytics")
    op.drop_constraint("ck_dim_course_environment", "dim_course", schema="analytics", type_="check")
    op.drop_column("dim_course", "description_present", schema="analytics")
    op.drop_column("dim_course", "environment", schema="analytics")
