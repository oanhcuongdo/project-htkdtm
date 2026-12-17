"""Management command to import verified open-license news corpus."""

from __future__ import annotations

import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from market.open_data_import import import_verified_news_corpus


class Command(BaseCommand):
    help = "Import verified open-license news records from a JSON manifest into Market models."

    def add_arguments(self, parser):
        parser.add_argument("json_path", type=str, help="Path to corpus_60_verified.json")

    def handle(self, *args, **options):
        path = Path(options["json_path"])
        if not path.is_file():
            raise CommandError(f"Corpus JSON not found: {path}")
        records = json.loads(path.read_text(encoding="utf-8"))
        runs = import_verified_news_corpus(records)
        for code, run in sorted(runs.items()):
            self.stdout.write(
                f"{code}: received={run.rows_received} created={run.created_count} "
                f"unchanged={run.unchanged_count} revised={run.revised_count}"
            )
