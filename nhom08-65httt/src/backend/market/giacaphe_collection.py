from hashlib import sha256
from urllib.parse import urlparse

import requests
from django.db import connection, transaction
from django.utils import timezone
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from market import giacaphe
from market.models import CollectionRun, PriceObservation, PriceSeries, QualityIssue, RawDocument, Source


MAX_HTML_BYTES = 5 * 1024 * 1024
GIACAPHE_LOCK_KEY = 813002


def collect_giacaphe(source_url=None, expected_date=None, region_code=None):
    """Download, retain, parse, and publish one Giacaphe page."""
    source_url = source_url or giacaphe.LATEST_URL
    _validate_source_url(source_url)
    source, _ = Source.objects.get_or_create(
        code="giacaphe", defaults={"name": "Giacaphe.com"}
    )

    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [GIACAPHE_LOCK_KEY])
        locked = cursor.fetchone()[0]
        if not locked:
            raise RuntimeError("A Giacaphe collection is already running")
        try:
            run = CollectionRun.objects.create(source=source, source_url=source_url)
            try:
                payload = download_html(run)
                html = _decode_html(payload)
                if region_code:
                    rows, issues = giacaphe.parse_regional_page(html, region_code)
                else:
                    rows, issues = giacaphe.parse_daily_page(html, expected_date)

                run.rows_received = len(rows) + len(issues)
                run.rejected_count = len(issues)
                QualityIssue.objects.bulk_create(
                    QualityIssue(run=run, line=line[:500], reason=reason[:200])
                    for line, reason in issues
                )
                if not rows:
                    raise ValueError("Giacaphe page contains no valid prices")
                publish_giacaphe_prices(run, rows)
                # Useful to the history command, without adding a schema field.
                run.effective_date = max(row.effective_date for row in rows)
                return run
            except Exception as error:
                run.status = CollectionRun.Status.FAILED
                run.error = f"{type(error).__name__}: {error}"[:2000]
                run.finished_at = timezone.now()
                run.save(update_fields=[
                    "status", "error", "finished_at", "rows_received", "rejected_count",
                ])
                raise
        finally:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [GIACAPHE_LOCK_KEY])


def download_html(run):
    retry = Retry(
        total=2,
        backoff_factor=0.5,
        status_forcelist=(500, 502, 503, 504),
        allowed_methods={"GET"},
        raise_on_status=False,
        respect_retry_after_header=False,
    )
    headers = {
        "User-Agent": "CafeFlowMarketCollector/1.0 (+https://giacaphe.com)",
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "vi,en;q=0.8",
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
                if len(payload) > MAX_HTML_BYTES:
                    raise ValueError("Giacaphe response exceeds the collection size limit")

    payload = bytes(payload)
    if not payload:
        raise ValueError("Giacaphe response is empty")
    run.collected_at = timezone.now()
    run.raw_document, _ = RawDocument.objects.get_or_create(
        source=run.source,
        source_url=run.source_url,
        content_hash=sha256(payload).hexdigest(),
        defaults={"payload": payload, "first_collected_at": run.collected_at},
    )
    run.save(update_fields=["collected_at", "raw_document"])
    return payload


@transaction.atomic
def publish_giacaphe_prices(run, rows):
    series_by_code = {}
    for row in rows:
        if row.code not in series_by_code:
            series_by_code[row.code] = PriceSeries.objects.get_or_create(
                source=run.source,
                code=row.code,
                defaults={
                    "name": row.name,
                    "commodity": row.commodity,
                    "price_type": row.price_type,
                    "market": row.market,
                    "contract_code": row.contract_code,
                    "currency": row.currency,
                    "unit": row.unit,
                },
            )[0]

    unique_days = {row.effective_date for row in rows}
    current = {
        (item.series_id, item.effective_date): item
        for item in PriceObservation.objects.filter(
            series__in=series_by_code.values(),
            effective_date__in=unique_days,
            is_current=True,
        )
    }
    for row in rows:
        series = series_by_code[row.code]
        previous = current.get((series.pk, row.effective_date))
        if previous and previous.value == row.value:
            run.unchanged_count += 1
            continue
        revision = 1
        if previous:
            previous.is_current = False
            previous.save(update_fields=["is_current"])
            revision = previous.revision + 1
            run.revised_count += 1
        else:
            run.created_count += 1
        PriceObservation.objects.create(
            series=series,
            effective_date=row.effective_date,
            value=row.value,
            run=run,
            revision=revision,
        )

    run.status = CollectionRun.Status.SUCCEEDED
    run.finished_at = timezone.now()
    run.save(update_fields=[
        "status", "finished_at", "rows_received", "rejected_count",
        "created_count", "revised_count", "unchanged_count",
    ])


def _decode_html(payload):
    import re

    match = re.search(rb"<meta[^>]+charset\s*=\s*[\"']?([\w-]+)", payload[:4096], re.IGNORECASE)
    encoding = match.group(1).decode("ascii", errors="ignore") if match else "utf-8"
    try:
        return payload.decode(encoding, errors="replace")
    except LookupError:
        return payload.decode("utf-8", errors="replace")


def _validate_source_url(source_url):
    parsed = urlparse(source_url)
    if parsed.scheme != "https" or parsed.hostname not in {"giacaphe.com", "www.giacaphe.com"}:
        raise ValueError("Giacaphe collector only accepts HTTPS URLs on giacaphe.com")
