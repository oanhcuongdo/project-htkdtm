"""Expose ETL environment and refresh status to Superset."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "f0a1b2c3d4e5"
down_revision: Union[str, Sequence[str], None] = "b8c9d0e1f2a3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "etl_batch_logs",
        sa.Column(
            "environment",
            sa.String(length=16),
            server_default="SANDBOX",
            nullable=False,
        ),
        schema="analytics",
    )
    op.execute(
        """
        CREATE OR REPLACE VIEW analytics.v_superset_etl_status AS
        SELECT
            environments.source_label,
            latest.batch_uuid AS latest_batch_id,
            latest.status AS latest_batch_status,
            latest.started_at AS latest_batch_started_at,
            latest.finished_at AS latest_batch_finished_at,
            successful.finished_at AS last_successful_refresh_at,
            latest.rows_read,
            latest.rows_inserted,
            latest.rows_updated,
            latest.rows_rejected
        FROM (VALUES ('REAL'), ('SANDBOX'), ('DEMO')) AS environments(source_label)
        LEFT JOIN LATERAL (
            SELECT
                batch_uuid,
                status,
                started_at,
                finished_at,
                rows_read,
                rows_inserted,
                rows_updated,
                rows_rejected
            FROM analytics.etl_batch_logs
            WHERE environment = environments.source_label
            ORDER BY started_at DESC, batch_id DESC
            LIMIT 1
        ) AS latest ON TRUE
        LEFT JOIN LATERAL (
            SELECT MAX(finished_at) AS finished_at
            FROM analytics.etl_batch_logs
            WHERE environment = environments.source_label
              AND status = 'success'
        ) AS successful ON TRUE
        """
    )


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS analytics.v_superset_etl_status")
    op.drop_column("etl_batch_logs", "environment", schema="analytics")
