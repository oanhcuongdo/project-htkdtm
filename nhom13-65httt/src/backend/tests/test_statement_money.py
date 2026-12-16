import pytest

from ingestion.statement_parser import StatementTabularParser


@pytest.mark.parametrize(
    ("raw_amount", "expected"),
    [
        ("1.234.567", 1234567),
        ("1.234,56", 1234.56),
        ("1,234.56", 1234.56),
        ("1,23", 1.23),
    ],
)
def test_statement_parser_accepts_valid_number_formats(raw_amount, expected):
    assert StatementTabularParser._parse_money(raw_amount) == expected


@pytest.mark.parametrize("raw_amount", ["1.2.3", "1,,234.56", "1.234.56"])
def test_statement_parser_rejects_malformed_number_grouping(raw_amount):
    with pytest.raises(ValueError, match="Số tiền không hợp lệ"):
        StatementTabularParser._parse_money(raw_amount)
