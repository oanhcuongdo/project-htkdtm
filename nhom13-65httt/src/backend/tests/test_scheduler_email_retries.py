from datetime import datetime, timezone

import pytest
import scheduler.cron_jobs as cron_jobs
from ingestion.models import RawTransactionDTO


def _email_dto():
    return RawTransactionDTO(
        bank_name="VCB",
        transaction_time=datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc),
        amount=-1000,
        direction="EXPENSE",
        raw_description="Coffee",
        source_type="EMAIL",
        raw_metadata={"email_message_id": "message-1"},
    )


def test_email_poll_marks_partial_etl_batch_for_retry(monkeypatch):
    failures = []

    class Collector:
        def is_configured(self):
            return True

        def collect_and_stage(self):
            return [_email_dto()]

        def mark_etl_failed(self, dtos, error_message):
            failures.append((dtos, error_message))

    class Runner:
        def run(self, dtos, pipeline_name):
            return {"status": "PARTIAL"}

    monkeypatch.setattr(cron_jobs, "IMAPEmailCollector", Collector)
    monkeypatch.setattr(cron_jobs, "ETLPipelineRunner", Runner)

    cron_jobs.job_poll_emails()

    assert len(failures) == 1
    assert failures[0][0][0].raw_metadata["email_message_id"] == "message-1"
    assert failures[0][1] == "ETL status: PARTIAL"


def test_email_poll_marks_exception_batch_for_retry(monkeypatch):
    failures = []

    class Collector:
        def is_configured(self):
            return True

        def collect_and_stage(self):
            return [_email_dto()]

        def mark_etl_failed(self, dtos, error_message):
            failures.append((dtos, error_message))

    class Runner:
        def run(self, dtos, pipeline_name):
            raise RuntimeError("database unavailable")

    monkeypatch.setattr(cron_jobs, "IMAPEmailCollector", Collector)
    monkeypatch.setattr(cron_jobs, "ETLPipelineRunner", Runner)

    with pytest.raises(RuntimeError, match="database unavailable"):
        cron_jobs.job_poll_emails()

    assert len(failures) == 1
    assert failures[0][1] == "ETL execution error: database unavailable"
