from datetime import date
from pathlib import Path

from django.core.management.base import BaseCommand

from market.worldbank_pink_sheet import import_worldbank_pink_sheet


class Command(BaseCommand):
    help = "Import monthly Arabica & Robusta benchmarks from World Bank Pink Sheet xlsx (CC BY 4.0)."

    def add_arguments(self, parser):
        parser.add_argument("xlsx_path", help="Path to CMO-Historical-Data-Monthly.xlsx")
        parser.add_argument("--min-month", default="2020-01-01", help="Minimum effective month YYYY-MM-DD")

    def handle(self, *args, **options):
        run = import_worldbank_pink_sheet(
            Path(options["xlsx_path"]),
            min_month=date.fromisoformat(options["min_month"]),
        )
        self.stdout.write(
            f"Run #{run.pk} {run.status}: received={run.rows_received} "
            f"created={run.created_count} revised={run.revised_count} "
            f"unchanged={run.unchanged_count}"
        )
