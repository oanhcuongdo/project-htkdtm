"""Add SmartEdu commerce, governance, audit tables and integrity constraints.

Revision ID: i3c4d5e6f7a8
Revises: h2b3c4d5e6f7
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "i3c4d5e6f7a8"
down_revision: Union[str, Sequence[str], None] = "h2b3c4d5e6f7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Governance & Audit tables
    op.create_table(
        "dataset_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("version_tag", sa.String(length=64), nullable=False),
        sa.Column("source_summary", sa.String(length=500), nullable=True),
        sa.Column("record_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("published_by", sa.Uuid(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["published_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_tag"),
    )
    op.create_index(
        "ix_dataset_versions_version_tag",
        "dataset_versions",
        ["version_tag"],
        unique=True,
    )
    op.create_index("ix_dataset_versions_is_active", "dataset_versions", ["is_active"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_role", sa.String(length=50), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column("target_id", sa.String(length=128), nullable=False),
        sa.Column("before_state", sa.JSON(), nullable=True),
        sa.Column("after_state", sa.JSON(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("ip_address", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_actor_id", "audit_logs", ["actor_id"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_target_type", "audit_logs", ["target_type"])
    op.create_index("ix_audit_logs_target_id", "audit_logs", ["target_id"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])

    # 2. Commerce tables: carts, cart_items, orders, order_items, refunds
    op.create_table(
        "carts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_carts_user_id", "carts", ["user_id"], unique=True)

    op.create_table(
        "cart_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("cart_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=False),
        sa.Column("added_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["cart_id"], ["carts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cart_id", "course_id", name="uq_cart_items_cart_course"),
    )
    op.create_index("ix_cart_items_cart_id", "cart_items", ["cart_id"])
    op.create_index("ix_cart_items_course_id", "cart_items", ["course_id"])

    op.create_table(
        "orders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_code", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("coupon_code", sa.String(length=64), nullable=True),
        sa.Column("subtotal_vnd", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("discount_vnd", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_vnd", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(length=8), nullable=False, server_default="VND"),
        sa.Column(
            "data_environment", sa.String(length=16), nullable=False, server_default="SANDBOX"
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_code"),
    )
    op.create_index("ix_orders_order_code", "orders", ["order_code"], unique=True)
    op.create_index("ix_orders_user_id", "orders", ["user_id"])
    op.create_index("ix_orders_status", "orders", ["status"])
    op.create_index("ix_orders_created_at", "orders", ["created_at"])

    op.create_table(
        "order_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("course_id", sa.Uuid(), nullable=True),
        sa.Column("course_title_snapshot", sa.String(length=255), nullable=False),
        sa.Column("unit_price_vnd", sa.Integer(), nullable=False),
        sa.Column("discount_vnd", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("final_price_vnd", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_order_items_order_id", "order_items", ["order_id"])
    op.create_index("ix_order_items_course_id", "order_items", ["course_id"])

    op.create_table(
        "refunds",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("payment_id", sa.Uuid(), nullable=False),
        sa.Column("order_item_id", sa.Uuid(), nullable=True),
        sa.Column("amount_vnd", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("requested_by", sa.Uuid(), nullable=True),
        sa.Column("processed_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["order_item_id"], ["order_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["processed_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_refunds_payment_id", "refunds", ["payment_id"])
    op.create_index("ix_refunds_order_item_id", "refunds", ["order_item_id"])
    op.create_index("ix_refunds_status", "refunds", ["status"])
    op.create_index("ix_refunds_created_at", "refunds", ["created_at"])

    # 3. Extend existing tables (backward-compatible)
    op.add_column(
        "courses",
        sa.Column("offer_type", sa.String(length=32), nullable=False, server_default="INTERNAL"),
    )
    op.add_column(
        "courses",
        sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="draft"),
    )
    op.add_column("courses", sa.Column("source_url", sa.String(length=1000), nullable=True))
    op.add_column("courses", sa.Column("dataset_version_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_courses_dataset_version_id",
        "courses",
        "dataset_versions",
        ["dataset_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_courses_offer_type", "courses", ["offer_type"])
    op.create_index("ix_courses_approval_status", "courses", ["approval_status"])
    op.create_index("ix_courses_dataset_version_id", "courses", ["dataset_version_id"])

    # Backfill approval_status from existing courses.status
    op.execute("UPDATE courses SET approval_status = 'approved' WHERE status = 'published'")
    op.execute(
        "UPDATE courses SET approval_status = status WHERE status IN ('pending_review', 'rejected')"
    )

    op.add_column("payments", sa.Column("order_id", sa.Uuid(), nullable=True))
    op.add_column("payments", sa.Column("idempotency_key", sa.String(length=255), nullable=True))
    op.create_foreign_key(
        "fk_payments_order_id",
        "payments",
        "orders",
        ["order_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_payments_order_id", "payments", ["order_id"])
    op.create_index(
        "ix_payments_idempotency_key", "payments", ["idempotency_key"], unique=True
    )

    op.add_column(
        "student_learning_profiles",
        sa.Column(
            "intake_skills_json",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'::json"),
        ),
    )
    op.add_column(
        "student_learning_profiles",
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
    )
    op.alter_column(
        "student_learning_profiles",
        "level",
        existing_type=sa.String(length=50),
        nullable=True,
        server_default=None,
    )

    op.add_column("crawl_batches", sa.Column("dataset_version_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_crawl_batches_dataset_version_id",
        "crawl_batches",
        "dataset_versions",
        ["dataset_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_crawl_batches_dataset_version_id", "crawl_batches", ["dataset_version_id"])

    # 4. Unique enrollment constraint (student_id, course_id)
    op.create_unique_constraint(
        "uq_enrollments_student_course",
        "enrollments",
        ["student_id", "course_id"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_enrollments_student_course", "enrollments", type_="unique")

    op.drop_index("ix_crawl_batches_dataset_version_id", table_name="crawl_batches")
    op.drop_constraint("fk_crawl_batches_dataset_version_id", "crawl_batches", type_="foreignkey")
    op.drop_column("crawl_batches", "dataset_version_id")

    op.execute("UPDATE student_learning_profiles SET level = 'beginner' WHERE level IS NULL")
    op.alter_column(
        "student_learning_profiles",
        "level",
        existing_type=sa.String(length=50),
        nullable=False,
        server_default="beginner",
    )
    op.drop_column("student_learning_profiles", "confirmed_at")
    op.drop_column("student_learning_profiles", "intake_skills_json")

    op.drop_index("ix_payments_idempotency_key", table_name="payments")
    op.drop_index("ix_payments_order_id", table_name="payments")
    op.drop_constraint("fk_payments_order_id", "payments", type_="foreignkey")
    op.drop_column("payments", "idempotency_key")
    op.drop_column("payments", "order_id")

    op.drop_index("ix_courses_dataset_version_id", table_name="courses")
    op.drop_index("ix_courses_approval_status", table_name="courses")
    op.drop_index("ix_courses_offer_type", table_name="courses")
    op.drop_constraint("fk_courses_dataset_version_id", "courses", type_="foreignkey")
    op.drop_column("courses", "dataset_version_id")
    op.drop_column("courses", "source_url")
    op.drop_column("courses", "approval_status")
    op.drop_column("courses", "offer_type")

    op.drop_table("refunds")
    op.drop_table("order_items")
    op.drop_table("orders")
    op.drop_table("cart_items")
    op.drop_table("carts")
    op.drop_table("audit_logs")
    op.drop_table("dataset_versions")
