from datetime import date, datetime, timezone
from uuid import uuid4

import pytest

from src.etl.analytics_batch import (
    date_dimension_values,
    run_analytics_batch,
    student_digest,
    _verify_cash_reconciliation,
)


SECRET = "test-only-analytics-hmac-secret-0123456789"


class FakeCursor:
    def __init__(self, *, prior_batch=None):
        self.prior_batch = prior_batch
        self.statements = []
        self._fetchone = None

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, sql, params=()):
        self.statements.append((sql, params))
        if "SELECT batch_id, status" in sql:
            self._fetchone = self.prior_batch
        else:
            self._fetchone = None

    def fetchone(self):
        return self._fetchone


class FakeConnection:
    def __init__(self, *, prior_batch=None):
        self.cursor_instance = FakeCursor(prior_batch=prior_batch)
        self.commits = 0
        self.rollbacks = 0
        self.closed = False

    def set_session(self, **_kwargs):
        pass

    def cursor(self, **_kwargs):
        return self.cursor_instance

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


def test_student_hash_is_stable_pseudonymous_and_keyed():
    first = student_digest("user:student-1", SECRET)
    assert first == student_digest("user:student-1", SECRET)
    assert first != student_digest("user:student-1", f"{SECRET}-different")
    assert first != student_digest("learner:student-1", SECRET)
    assert len(first) == 64
    with pytest.raises(ValueError, match="at least 32 bytes"):
        student_digest("student-1", "short")


def test_date_dimension_values_are_calendar_correct():
    values = date_dimension_values(date(2024, 2, 29))
    assert values["date_key"] == 20240229
    assert values["day_of_week"] == 4
    assert values["quarter_number"] == 1
    assert values["is_month_end"] is True
    assert date_dimension_values(datetime(2026, 11, 29, tzinfo=timezone.utc))["date_key"] == 20261129
    with pytest.raises(ValueError, match="key range"):
        date_dimension_values(date(1999, 12, 31))


@pytest.mark.parametrize(
    ("before", "existing", "after", "source_count", "source_amount"),
    [
        ({"row_count": 2, "amount": 300}, {"row_count": 2, "amount": 300},
         {"row_count": 3, "amount": 500}, 3, 500),
        ({"row_count": 3, "amount": 500}, {"row_count": 3, "amount": 500},
         {"row_count": 3, "amount": 500}, 3, 500),
        ({"row_count": 0, "amount": 0}, {"row_count": 0, "amount": 0},
         {"row_count": 2, "amount": 700}, 2, 700),
    ],
)
def test_cash_reconciliation_checks_delta_and_full_snapshot(
    before, existing, after, source_count, source_amount
):
    _verify_cash_reconciliation(
        before,
        existing,
        after,
        source_count=source_count,
        source_amount=source_amount,
    )


def test_cash_reconciliation_rejects_a_mismatched_total():
    with pytest.raises(ValueError, match="cash reconciliation failed"):
        _verify_cash_reconciliation(
            {"row_count": 1, "amount": 100},
            {"row_count": 1, "amount": 100},
            {"row_count": 1, "amount": 150},
            source_count=1,
            source_amount=100,
        )


def test_successful_batch_id_is_a_noop_on_retry():
    batch_id = str(uuid4())
    connection = FakeConnection(prior_batch={"batch_id": 4, "status": "success"})

    result = run_analytics_batch(
        batch_id=batch_id,
        environment="DEMO",
        hash_secret=SECRET,
        connection_factory=lambda: connection,
    )

    assert result == {"batch_id": batch_id, "status": "success", "already_succeeded": True}
    assert connection.commits == 1
    assert connection.rollbacks == 0
    assert connection.closed


def test_pipeline_error_rolls_back_and_records_failed_status(monkeypatch):
    batch_id = str(uuid4())
    fact_connection = FakeConnection()
    failure_connection = FakeConnection()
    connections = iter((fact_connection, failure_connection))

    def connect():
        return next(connections)

    def fail_pipeline(*_args, **_kwargs):
        raise ValueError("invalid source row")

    monkeypatch.setattr("src.etl.analytics_batch._load_and_upsert", fail_pipeline)

    with pytest.raises(ValueError, match="invalid source row"):
        run_analytics_batch(
            batch_id=batch_id,
            environment="SANDBOX",
            hash_secret=SECRET,
            connection_factory=connect,
        )

    assert fact_connection.rollbacks == 1
    assert fact_connection.commits == 0
    assert failure_connection.commits == 1
    failed_log = [
        (sql, params)
        for sql, params in failure_connection.cursor_instance.statements
        if "VALUES (%s, %s, %s, now(), now(), 'failed'" in sql
    ]
    assert len(failed_log) == 1
    assert failed_log[0][1][0] == batch_id
    assert failed_log[0][1][3] == "Batch rolled back (ValueError)"
