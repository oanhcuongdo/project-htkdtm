import re
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from market import ico
from market.collection import collect_ico


class Command(BaseCommand):
    help = "Download the ICO daily indicator PDF, retain raw data and publish valid prices."

    def add_arguments(self, parser):
        selection = parser.add_mutually_exclusive_group()
        selection.add_argument("--month", help="One ICO archive month in YYYY-MM format")
        selection.add_argument(
            "--months", type=int,
            help="Collect the current PDF and archives for this many consecutive months",
        )

    def handle(self, *args, **options):
        months = options.get("months")
        if months is not None:
            if not 1 <= months <= 36:
                raise CommandError("--months must be between 1 and 36")
            return self.collect_history(months)

        month_arg = options["month"]
        expected_month = None
        url = ico.CURRENT_URL
        if month_arg:
            try:
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", month_arg):
                    raise ValueError
                archive_date = date.fromisoformat(f"{month_arg}-01")
                url = ico.source_url_for_month(archive_date, timezone.localdate())
            except ValueError as error:
                raise CommandError("--month must be a valid YYYY-MM no later than the current month") from error
            expected_month = (archive_date.year, archive_date.month)
        try:
            run = collect_ico(url, expected_month)
        except Exception as error:
            raise CommandError(f"ICO collection failed: {error}") from error
        self.stdout.write(self.run_summary(run))

    def collect_history(self, months):
        today = timezone.localdate()
        current_month = today.year, today.month
        targets = [self.month_before(current_month, offset) for offset in range(months - 1, -1, -1)]
        failures = []
        for target in targets:
            target_date = date(target[0], target[1], 1)
            url = ico.source_url_for_month(target_date, today)
            try:
                run = collect_ico(url, target)
            except Exception as error:
                failures.append(f"{target[0]:04d}-{target[1]:02d}: {type(error).__name__}: {error}")
                continue
            self.stdout.write(self.run_summary(run, target))
        if failures:
            raise CommandError("ICO history collection had failures: " + "; ".join(failures))

    @staticmethod
    def month_before(month, offset):
        index = month[0] * 12 + month[1] - 1 - offset
        return index // 12, index % 12 + 1

    @staticmethod
    def run_summary(run, month=None):
        prefix = f"month={month[0]:04d}-{month[1]:02d} " if month else ""
        valid_days = run.rows_received - run.rejected_count
        return (
            f"{prefix}run={run.pk} http={run.http_status} raw={run.raw_document_id} "
            f"valid_days={valid_days} rows={run.rows_received} rejected_rows={run.rejected_count} "
            f"created_prices={run.created_count} revised_prices={run.revised_count} "
            f"unchanged_prices={run.unchanged_count}"
        )
