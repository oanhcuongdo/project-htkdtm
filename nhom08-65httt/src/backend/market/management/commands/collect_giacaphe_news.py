from django.core.management.base import BaseCommand, CommandError

from market.news_collection import collect_giacaphe_news


class Command(BaseCommand):
    help = "Collect Giacaphe market news metadata and short RSS excerpts."

    def handle(self, *args, **options):
        try:
            run = collect_giacaphe_news()
        except Exception as error:
            raise CommandError(f"Giacaphe news collection failed: {error}") from error
        self.stdout.write(
            f"run={run.pk} http={run.http_status} source={run.source.code} "
            f"items={run.rows_received} rejected={run.rejected_count} "
            f"created={run.created_count} revised={run.revised_count} "
            f"unchanged={run.unchanged_count}"
        )
