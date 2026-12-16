import pytest

from ingestion.statement_parser import StatementTabularParser


@pytest.mark.parametrize(
    ("header", "row", "error"),
    [
        ("Amount,Description\n", "100,Coffee\n", "cột ngày giao dịch"),
        ("Date,Description\n", "2026-12-16,Coffee\n", "cột số tiền giao dịch"),
    ],
)
def test_csv_parser_rejects_missing_required_columns(header, row, error, tmp_path):
    statement = tmp_path / "statement.csv"
    statement.write_text(header + row, encoding="utf-8")

    with pytest.raises(ValueError, match=error):
        StatementTabularParser().parse_file(str(statement), save_to_staging=False)
