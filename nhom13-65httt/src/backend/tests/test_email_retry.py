from contextlib import contextmanager
from datetime import datetime, timezone

import pytest

import ingestion.email_collector.imap_client as imap_client
from ingestion.models import RawTransactionDTO


def test_email_with_failed_parse_can_be_reprocessed(monkeypatch):
    class Result:
        def __init__(self, row):
            self.row = row

        def first(self):
            return self.row

    class Session:
        status = None

        def execute(self, query, params):
            query_text = str(query)
            if self.status is None:
                self.status = params["status"]
                return Result((1,))
            if self.status == "FAILED" and "IN ('FAILED', 'PARSED')" in query_text:
                self.status = params["status"]
                return Result((1,))
            return Result(None)

    session = Session()

    @contextmanager
    def get_session():
        yield session

    dto = RawTransactionDTO(
        bank_name="VCB",
        transaction_time=datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc),
        amount=-1000,
        direction="EXPENSE",
        raw_description="Coffee",
        source_type="EMAIL",
    )
    monkeypatch.setattr(imap_client, "get_db_session", get_session)
    monkeypatch.setattr(imap_client, "parse_bank_email", lambda *_: None)

    raw_email = ("message-1", "alerts@vcb.com.vn", "Balance update", "", "text", datetime.now(timezone.utc))
    collector = imap_client.IMAPEmailCollector()

    assert collector.process_raw_emails([raw_email]) == []
    assert session.status == "FAILED"

    monkeypatch.setattr(imap_client, "parse_bank_email", lambda *_: dto)

    assert collector.process_raw_emails([raw_email]) == [dto]
    assert session.status == "PARSED"
    assert dto.raw_metadata["email_message_id"] == "message-1"


def test_email_with_parsed_status_can_be_retried_after_etl_failure(monkeypatch):
    class Result:
        def first(self):
            return (1,)

    class Session:
        def execute(self, query, params):
            assert "IN ('FAILED', 'PARSED')" in str(query)
            assert params["status"] == "PARSED"
            return Result()

    @contextmanager
    def get_session():
        yield Session()

    monkeypatch.setattr(imap_client, "get_db_session", get_session)
    monkeypatch.setattr(
        imap_client,
        "parse_bank_email",
        lambda *_: RawTransactionDTO(
            bank_name="VCB",
            transaction_time=datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc),
            amount=-1000,
            direction="EXPENSE",
            raw_description="Coffee",
            source_type="EMAIL",
        ),
    )
    raw_email = ("message-2", "alerts@vcb.com.vn", "Balance update", "", "text", datetime.now(timezone.utc))

    dtos = imap_client.IMAPEmailCollector().process_raw_emails([raw_email])

    assert len(dtos) == 1
    assert dtos[0].raw_metadata["email_message_id"] == "message-2"


def test_mark_etl_processed_updates_staged_email_status(monkeypatch):
    executed = []

    class Session:
        def execute(self, query, params):
            executed.append((str(query), params))

    @contextmanager
    def get_session():
        yield Session()

    monkeypatch.setattr(imap_client, "get_db_session", get_session)
    dto = RawTransactionDTO(
        bank_name="VCB",
        transaction_time=datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc),
        amount=-1000,
        direction="EXPENSE",
        raw_description="Coffee",
        source_type="EMAIL",
        raw_metadata={"email_message_id": "message-1"},
    )

    imap_client.IMAPEmailCollector().mark_etl_processed([dto])

    query, params = executed[0]
    assert "SET parsed_status = 'PROCESSED'" in query
    assert params == {"msg_id": "message-1"}


@pytest.mark.parametrize("limit", [0, -1])
def test_email_fetch_rejects_non_positive_limit(limit):
    with pytest.raises(ValueError, match="Giới hạn email phải là số nguyên dương"):
        imap_client.IMAPEmailCollector().fetch_recent_emails(limit)
