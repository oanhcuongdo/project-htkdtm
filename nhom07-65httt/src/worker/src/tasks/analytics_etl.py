
"""Scheduled analytics warehouse refresh task."""

from celery_app import celery_app
from src.etl.analytics_batch import run_analytics_batch


@celery_app.task(name="run_analytics_etl_batch", bind=True, max_retries=3)
def run_analytics_etl_batch(self, batch_id: str | None = None) -> dict[str, object]:
    """Run an atomic analytics batch; Celery retries use a stable batch UUID."""
    selected_id = batch_id or self.request.id
    try:
        return run_analytics_batch(batch_id=selected_id)
    except Exception as error:
        raise self.retry(exc=error, countdown=60)
"""Celery Task for Scheduled Batch ETL to Data Warehouse (analytics).

Module 10: Batch ETL Idempotent & Kiem tra nap
Phu trach: Nguyen Van Tien (AI Goi y & Data Warehouse / BI)
"""

import logging
import sys
from pathlib import Path

from celery_app import celery_app
from src.core.config import settings
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError

# Locate the repository root in development or the packaged /app directory in Docker.
for candidate in Path(__file__).resolve().parents:
    if (candidate / "analytics" / "etl_pipeline.py").is_file():
        if str(candidate) not in sys.path:
            sys.path.insert(0, str(candidate))
        break

logger = logging.getLogger("celery_analytics_etl")


@celery_app.task(
    name="run_analytics_etl_task",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    acks_late=True,
)
def run_analytics_etl_task(
    self,
    batch_uuid: str | None = None,
    environment: str = "SANDBOX",
    dry_run: bool = False,
) -> dict:
    """Chay dinh ky hoac goi thu cong tien trinh Batch ETL tu PostgreSQL sang schema analytics.

    Dam bao tinh luy nghiem (Idempotent), doi chieu tong tien nguon-dich, va tu dong rollback neu loi.
    """
    engine = None
    try:
        from analytics.etl_pipeline import AnalyticsETLEngine

        sync_db_url = settings.DATABASE_URL.replace("+asyncpg", "")
        engine = create_engine(sync_db_url)
        etl_engine = AnalyticsETLEngine(engine)

        logger.info(f"Bat dau Celery Task ETL (Batch={batch_uuid}, Env={environment}, DryRun={dry_run})")
        result = etl_engine.run_batch(
            batch_uuid=batch_uuid,
            environment=environment,
            dry_run=dry_run,
        )
        logger.info(f"Celery Task ETL Hoan thanh: {result}")
        return result

    except OperationalError as exc:
        logger.error(f"Ket noi database khi chay ETL that bai: {exc}", exc_info=True)
        raise self.retry(exc=exc)
    except Exception as exc:
        logger.error(f"Celery Task ETL that bai: {exc}", exc_info=True)
        raise
    finally:
        if engine is not None:
            engine.dispose()
