from datetime import date

from django.core.management.base import BaseCommand

from market.frankfurter import collect_frankfurter


class Command(BaseCommand):
    help = "Collect USD/VND reference exchange rates from Frankfurter API v2."

    def add_arguments(self, parser):
        parser.add_argument("--from-date", default="2026-09-01", help="Start date YYYY-MM-DD")
        parser.add_argument("--to-date", default=None, help="End date YYYY-MM-DD (defaults to today ICT)")

    def handle(self, *args, **options):
        from_date = date.fromisoformat(options["from_date"])
        to_date = date.fromisoformat(options["to_date"]) if options["to_date"] else None
        run = collect_frankfurter(from_date=from_date, to_date=to_date)
        self.stdout.write(
            f"Run #{run.pk} {run.status}: received={run.rows_received} "
            f"created={run.created_count} revised={run.revised_count} "
            f"unchanged={run.unchanged_count} rejected={run.rejected_count}"
        )
