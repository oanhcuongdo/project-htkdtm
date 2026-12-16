import pytest

from ingestion.email_collector.parsers import parse_bank_email


@pytest.mark.parametrize(
    ("sender", "subject", "body"),
    [
        (
            "VCBDigibank@vietcombank.com.vn",
            "Thông báo biến động VCB",
            "Số tiền: -5,000 VND lúc 16/12/2026 10:00",
        ),
        (
            "alerts@mbbank.com.vn",
            "Biến động số dư MB Bank",
            "GD: -5,000 VND lúc 16/12/2026 10:00",
        ),
        (
            "alerts@techcombank.com.vn",
            "Techcombank",
            "Giao dịch: -5,000 VND lúc 16/12/2026 10:00",
        ),
        (
            "no-reply@momo.vn",
            "MoMo",
            "Thanh toán: -5.000đ lúc 16/12/2026 10:00",
        ),
    ],
)
def test_email_parser_does_not_invent_missing_account_masks(sender, subject, body):
    dto = parse_bank_email(sender, subject, body)

    assert dto is not None
    assert dto.account_number_mask is None
