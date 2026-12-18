import pytest

from ingestion.email_collector.parsers import parse_bank_email


@pytest.mark.parametrize(
    ("sender", "subject", "body"),
    [
        ("VCBDigibank@vietcombank.com.vn", "Thông báo biến động VCB", "Số tiền: -5,000 VND"),
        ("alerts@mbbank.com.vn", "Biến động số dư MB Bank", "GD: -5,000 VND"),
        ("alerts@techcombank.com.vn", "Techcombank", "Giao dịch: -5,000 VND"),
        ("no-reply@momo.vn", "MoMo", "Thanh toán: -5.000đ"),
    ],
)
def test_bank_email_parser_rejects_missing_transaction_date(sender, subject, body):
    assert parse_bank_email(sender, subject, body) is None


@pytest.mark.parametrize(
    ("sender", "subject", "body"),
    [
        ("VCBDigibank@vietcombank.com.vn", "Thông báo biến động VCB", "Số tiền: -5,000 VND lúc 31/02/2026 10:00"),
        ("alerts@mbbank.com.vn", "Biến động số dư MB Bank", "GD: -5,000 VND lúc 31/02/2026 10:00"),
        ("alerts@techcombank.com.vn", "Techcombank", "Giao dịch: -5,000 VND lúc 31/02/2026 10:00"),
        ("no-reply@momo.vn", "MoMo", "Thanh toán: -5.000đ lúc 31/02/2026 10:00"),
    ],
)
def test_bank_email_parser_rejects_invalid_transaction_date(sender, subject, body):
    assert parse_bank_email(sender, subject, body) is None
