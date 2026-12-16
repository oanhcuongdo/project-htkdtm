from contextlib import contextmanager

import ingestion.statement_parser.csv_parser as csv_parser
from ingestion.statement_parser import StatementTabularParser


def test_csv_parser_stages_rows_with_both_debit_and_credit(monkeypatch, tmp_path):
    statement = tmp_path / "statement.csv"
    statement.write_text(
        "Date,Debit,Credit,Description\n"
        "2026-12-01,100,200,Conflicting amounts\n"
        "2026-12-02,100,,Valid debit\n",
        encoding="utf-8",
    )
    staged_rows = []

    class Session:
        def execute(self, query, params):
            staged_rows.append((str(query), params))

    @contextmanager
    def get_session():
        yield Session()

    monkeypatch.setattr(csv_parser, "get_db_session", get_session)

    transactions = StatementTabularParser().parse_file(str(statement))

    assert len(transactions) == 1
    assert transactions[0].amount == -100
    assert len(staged_rows) == 2
    assert staged_rows[0][1]["parsed_status"] == "FAILED"
    assert "đồng thời" in staged_rows[0][1]["error_message"]
    assert staged_rows[1][1]["parsed_status"] == "PARSED"


def test_csv_parser_stages_rows_with_invalid_dates(monkeypatch, tmp_path):
    statement = tmp_path / "statement.csv"
    statement.write_text(
        "Date,Amount,Description\n"
        "not-a-date,200,Invalid date\n"
        "2026-12-02,100,Valid transaction\n",
        encoding="utf-8",
    )
    staged_rows = []

    class Session:
        def execute(self, query, params):
            staged_rows.append((str(query), params))

    @contextmanager
    def get_session():
        yield Session()

    monkeypatch.setattr(csv_parser, "get_db_session", get_session)

    transactions = StatementTabularParser().parse_file(str(statement))

    assert len(transactions) == 1
    assert transactions[0].amount == 100
    assert staged_rows[0][1]["parsed_status"] == "FAILED"
    assert "Ngày giao dịch không hợp lệ" in staged_rows[0][1]["error_message"]
