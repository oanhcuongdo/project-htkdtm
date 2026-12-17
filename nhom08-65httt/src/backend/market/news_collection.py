from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from market import giacaphe_news
from market.models import CollectionRun, NewsArticle, QualityIssue, Source


NEWS_LOCK_KEY = 813004


def collect_giacaphe_news():
    """Collect Giacaphe RSS metadata and optionally retain its short description."""
    source, _ = Source.objects.get_or_create(
        code=giacaphe_news.SOURCE_CODE,
        defaults={"name": "Giacaphe.com"},
    )

    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [NEWS_LOCK_KEY])
        if not cursor.fetchone()[0]:
            raise RuntimeError("A Giacaphe news collection is already running")
        try:
            run = CollectionRun.objects.create(source=source, source_url=giacaphe_news.FEED_URL)
            try:
                payload = download_feed(run)
                items, issues = giacaphe_news.parse_feed(
                    payload, include_description=settings.CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED,
                )
                run.rows_received = len(items) + len(issues)
                run.rejected_count = len(issues)
                QualityIssue.objects.bulk_create(
                    QualityIssue(run=run, line=line[:500], reason=reason[:200])
                    for line, reason in issues
                )
                if not items:
                    raise ValueError("Giacaphe RSS feed has no valid article metadata")
                publish_news(run, items)
                return run
            except Exception as error:
                run.status = CollectionRun.Status.FAILED
                run.error = type(error).__name__[:2000]
                run.finished_at = timezone.now()
                run.save(update_fields=["status", "error", "finished_at", "rows_received", "rejected_count"])
                raise
        finally:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [NEWS_LOCK_KEY])


def download_feed(run):
    retry = Retry(
        total=2,
        backoff_factor=0.5,
        status_forcelist=(500, 502, 503, 504),
        allowed_methods={"GET"},
        raise_on_status=False,
        respect_retry_after_header=False,
    )
    headers = {
        "User-Agent": "CafeFlowMarketNewsCollector/1.0 (+https://giacaphe.com)",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
    }
    with requests.Session() as session:
        session.headers.update(headers)
        session.mount("https://", HTTPAdapter(max_retries=retry))
        with session.get(run.source_url, timeout=(5, 20), stream=True) as response:
            run.http_status = response.status_code
            run.save(update_fields=["http_status"])
            response.raise_for_status()
            payload = bytearray()
            for chunk in response.iter_content(chunk_size=64 * 1024):
                payload.extend(chunk)
                if len(payload) > giacaphe_news.MAX_FEED_BYTES:
                    raise ValueError("Giacaphe RSS feed exceeds the collection size limit")
    if not payload:
        raise ValueError("Giacaphe RSS feed response is empty")
    run.collected_at = timezone.now()
    run.save(update_fields=["collected_at"])
    return bytes(payload)


@transaction.atomic
def publish_news(run, items):
    now = run.collected_at or timezone.now()
    for item in items:
        article = NewsArticle.objects.select_for_update().filter(
            source=run.source,
            original_url=item.original_url,
        ).first()
        if article is None:
            NewsArticle.objects.create(
                source=run.source,
                original_url=item.original_url,
                title=item.title,
                published_at=item.published_at,
                collected_at=now,
                content_hash=item.content_hash,
                quality_status=item.quality_status,
                topic=item.topic,
                content_excerpt="",
                rss_description=item.content_excerpt,
            )
            run.created_count += 1
            continue

        if article.content_hash == item.content_hash:
            article.collected_at = now
            if article.content_excerpt or article.rss_description != item.content_excerpt:
                article.content_excerpt = ""
                article.rss_description = item.content_excerpt
                article.save(update_fields=["collected_at", "content_excerpt", "rss_description"])
                run.revised_count += 1
            else:
                article.save(update_fields=["collected_at"])
                run.unchanged_count += 1
            continue

        article.title = item.title
        article.published_at = item.published_at
        article.collected_at = now
        article.content_hash = item.content_hash
        article.quality_status = item.quality_status
        article.topic = item.topic
        article.content_excerpt = ""
        article.rss_description = item.content_excerpt
        article.article_highlights = ""
        article.highlights_checked_hash = ""
        article.save(update_fields=[
            "title", "published_at", "collected_at", "content_hash", "quality_status",
            "topic", "content_excerpt", "rss_description", "article_highlights", "highlights_checked_hash",
        ])
        run.revised_count += 1

    run.status = CollectionRun.Status.SUCCEEDED
    run.finished_at = timezone.now()
    run.save(update_fields=[
        "status", "finished_at", "created_count", "revised_count", "unchanged_count",
        "rows_received", "rejected_count",
    ])
