from datetime import datetime, timedelta, timezone

import pytest

from ingestion.email_collector.imap_client import _parse_received_at


def test_received_at_uses_email_date_header_when_timezone_is_present():
    received_at = _parse_received_at(
        "Tue, 16 Dec 2026 12:00:00 +0000",
        b'1 (RFC822 {0} INTERNALDATE "16-Dec-2026 19:00:00 +0700")',
    )

    assert received_at == datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)


def test_received_at_falls_back_to_imap_internal_date():
    received_at = _parse_received_at(
        "not a valid date",
        b'1 (RFC822 {0} INTERNALDATE "16-Dec-2026 19:00:00 +0700")',
    )

    assert received_at == datetime(2026, 12, 16, 19, 0, tzinfo=timezone(timedelta(hours=7)))


def test_received_at_rejects_missing_valid_dates():
    with pytest.raises(ValueError, match="IMAP INTERNALDATE"):
        _parse_received_at("not a valid date", b"1 (RFC822 {0})")
