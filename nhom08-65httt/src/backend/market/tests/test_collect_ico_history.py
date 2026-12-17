from datetime import date
from io import StringIO
from types import SimpleNamespace
from unittest.mock import call, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from market import ico


class CollectIcoHistoryCommandTests(SimpleTestCase):
    @patch("market.management.commands.collect_ico.timezone.localdate", return_value=date(2026, 11, 29))
    @patch("market.management.commands.collect_ico.collect_ico")
    def test_explicit_current_month_uses_current_pdf_not_archive(self, collect_mock, _localdate_mock):
        collect_mock.return_value = SimpleNamespace(
            pk=1,
            http_status=200,
            raw_document_id=1,
            rows_received=19,
            rejected_count=0,
            created_count=0,
            revised_count=0,
            unchanged_count=95,
        )

        call_command("collect_ico", "--month", "2026-11", stdout=StringIO())

        collect_mock.assert_called_once_with(ico.CURRENT_URL, (2026, 11))

    @patch("market.management.commands.collect_ico.timezone.localdate", return_value=date(2026, 11, 29))
    def test_explicit_future_month_is_rejected(self, _localdate_mock):
        with self.assertRaisesMessage(CommandError, "no later than the current month"):
            call_command("collect_ico", "--month", "2026-12", stdout=StringIO())

    @patch("market.management.commands.collect_ico.timezone.localdate", return_value=date(2026, 11, 29))
    @patch("market.management.commands.collect_ico.collect_ico")
    def test_three_months_collects_archives_then_current_and_reports_valid_days(
        self, collect_mock, _localdate_mock
    ):
        collect_mock.side_effect = [
            SimpleNamespace(
                pk=run_id,
                http_status=200,
                raw_document_id=run_id,
                rows_received=day_count,
                rejected_count=0,
                created_count=day_count * len(ico.SERIES),
                revised_count=0,
                unchanged_count=0,
            )
            for run_id, day_count in ((1, 22), (2, 22), (3, 19))
        ]
        output = StringIO()

        call_command("collect_ico", "--months", "3", stdout=output)

        self.assertEqual(collect_mock.call_args_list, [
            call(ico.ARCHIVE_URL.format(year=2026, month=9), (2026, 9)),
            call(ico.ARCHIVE_URL.format(year=2026, month=10), (2026, 10)),
            call(ico.CURRENT_URL, (2026, 11)),
        ])
        self.assertIn("month=2026-09", output.getvalue())
        self.assertIn("month=2026-10", output.getvalue())
        self.assertIn("month=2026-11", output.getvalue())
        self.assertIn("valid_days=19", output.getvalue())

    def test_months_must_be_between_one_and_thirty_six(self):
        with self.assertRaisesMessage(CommandError, "--months must be between 1 and 36"):
            call_command("collect_ico", "--months", "0", stdout=StringIO())
