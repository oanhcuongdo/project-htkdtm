import re
from datetime import date, timedelta

import requests
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from market import giacaphe
from market.giacaphe_collection import collect_giacaphe


class Command(BaseCommand):
    help = "Collect Giacaphe domestic coffee prices and republished futures prices."

    def add_arguments(self, parser):
        selection = parser.add_mutually_exclusive_group()
        selection.add_argument("--date", help="Collect one archive day in YYYY-MM-DD format")
        selection.add_argument(
            "--days", type=int,
            help="Collect the latest page and archive pages for this many calendar days",
        )

    def handle(self, *args, **options):
        date_arg = options.get("date")
        days = options.get("days")
        if days is not None and not 1 <= days <= 366:
            raise CommandError("--days must be between 1 and 366")

        if date_arg:
            target = self.parse_date(date_arg)
            if target > timezone.localdate():
                raise CommandError("--date cannot be in the future")
            try:
                run = collect_giacaphe(giacaphe.archive_url_for_day(target), target)
            except Exception as error:
                raise CommandError(f"Giacaphe collection failed: {error}") from error
            self.stdout.write(self.run_summary(run))
            return

        # The stable domestic landing page points at the latest publication and
        # avoids guessing whether Giacaphe has published today's dated archive.
        try:
            latest_run = collect_giacaphe(giacaphe.LATEST_URL)
        except Exception as error:
            raise CommandError(f"Latest Giacaphe collection failed: {error}") from error
        self.stdout.write(self.run_summary(latest_run, label="latest"))

        if days is None or days == 1:
            self.collect_regional_pages()
            return

        self.collect_regional_pages()
        archive_failures = []
        for offset in range(days - 1, 0, -1):
            target = latest_run.effective_date - timedelta(days=offset)
            try:
                run = collect_giacaphe(giacaphe.archive_url_for_day(target), target)
            except Exception as error:
                if self.http_status(error) == 404:
                    self.stdout.write(f"skip date={target.isoformat()} http=404 (no publication)")
                else:
                    message = f"date={target.isoformat()}: {type(error).__name__}: {error}"
                    archive_failures.append(message)
                    self.stderr.write(self.style.WARNING(f"warning {message}"))
                continue
            self.stdout.write(self.run_summary(run, label=target.isoformat()))
        if archive_failures:
            self.stderr.write(self.style.WARNING(
                f"Completed with {len(archive_failures)} archive collection warning(s)."
            ))

    def collect_regional_pages(self):
        for region_code, source_url in giacaphe.REGIONAL_URLS.items():
            try:
                run = collect_giacaphe(source_url, region_code=region_code)
            except Exception as error:
                self.stderr.write(self.style.WARNING(
                    f"warning region={region_code}: {type(error).__name__}: {error}"
                ))
                continue
            self.stdout.write(self.run_summary(run, label=f"region={region_code}"))

    @staticmethod
    def parse_date(value):
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError
            return date.fromisoformat(value)
        except ValueError as error:
            raise CommandError("--date must be a valid YYYY-MM-DD date") from error

    @staticmethod
    def http_status(error):
        response = getattr(error, "response", None)
        return getattr(response, "status_code", None)

    @staticmethod
    def run_summary(run, label=None):
        prefix = f"{label} " if label else ""
        valid_rows = run.rows_received - run.rejected_count
        return (
            f"{prefix}run={run.pk} http={run.http_status} raw={run.raw_document_id} "
            f"effective_date={run.effective_date.isoformat()} valid_rows={valid_rows} "
            f"rejected_rows={run.rejected_count} created_prices={run.created_count} "
            f"revised_prices={run.revised_count} unchanged_prices={run.unchanged_count}"
        )
