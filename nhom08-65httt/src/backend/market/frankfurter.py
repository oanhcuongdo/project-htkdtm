"""Collector for Frankfurter API v2 USD/VND reference exchange rates."""

from __future__ import annotations

from datetime import date, datetime, time, timezone as dt_timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

import requests
from django.db import connection, transaction
from django.utils import timezone

from market.models import (
    CollectionRun,
    ExchangeRateObservation,
    QualityIssue,
    RawDocument,
    Source,
)

FRANKFURTER_SOURCE_CODE = "frankfurter"
FRANKFURTER_SOURCE_NAME = "Frankfurter Reference FX (USD-pivot blend)"
DEFAULT_API_BASE = "https://api.frankfurter.dev/v2"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
FRANKFURTER_LOCK_KEY = 813005
VIETNAM_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def build_frankfurter_range_url(from_date: date, to_date: date, api_base: str = DEFAULT_API_BASE) -> str:
    return f"{api_base.rstrip('/')}/rates?base=USD&quotes=VND&from={from_date.isoformat()}&to={to_date.isoformat()}"


def parse_frankfurter_rates(payload: bytes, *, as_of_date: date | None = None):
    """Parse and validate Frankfurter v2 /rates JSON payload into normalized rows and issues."""
    cutoff = as_of_date or timezone.now().astimezone(VIETNAM_TZ).date()
    data = json.loads(payload.decode("utf-8"))
    if not isinstance(data, list):
        raise ValueError("Frankfurter payload must be a JSON list")

    rows = []
    issues = []
    seen_dates: set[date] = set()
    for item in data:
        if not isinstance(item, dict):
            issues.append((str(item)[:500], "invalid_record_type"))
            continue
        raw_date = str(item.get("date") or "").strip()
        base = str(item.get("base") or "").strip().upper()
        quote = str(item.get("quote") or "").strip().upper()
        raw_rate = item.get("rate")
        if base != "USD" or quote != "VND":
            issues.append((json.dumps(item, ensure_ascii=False)[:500], "unexpected_currency_pair"))
            continue
        try:
            obs_date = date.fromisoformat(raw_date)
        except ValueError:
            issues.append((json.dumps(item, ensure_ascii=False)[:500], "invalid_date"))
            continue
        if obs_date > cutoff:
            issues.append((json.dumps(item, ensure_ascii=False)[:500], "future_effective_date"))
            continue
        if obs_date in seen_dates:
            issues.append((json.dumps(item, ensure_ascii=False)[:500], "duplicate_date_in_payload"))
            continue
        try:
            dec_rate = Decimal(str(raw_rate).strip()).quantize(Decimal("0.0001"))
        except (InvalidOperation, ValueError, AttributeError):
            issues.append((json.dumps(item, ensure_ascii=False)[:500], "invalid_rate"))
            continue
        if not dec_rate.is_finite() or dec_rate <= 0:
            issues.append((json.dumps(item, ensure_ascii=False)[:500], "non_positive_rate"))
            continue
        seen_dates.add(obs_date)
        # Store at 00:00 UTC (07:00 ICT) since Frankfurter v2 provides date-only daily reference rates
        # without a publication timestamp; avoids placing today's rate in the future relative to as_of.
        effective_at = datetime.combine(obs_date, time(0, 0, 0), tzinfo=dt_timezone.utc)
        rows.append({
            "currency_code": "USD",
            "currency_name": "US Dollar (Tham chiếu Frankfurter)",
            "rate_type": ExchangeRateObservation.RateType.REFERENCE,
            "effective_at": effective_at,
            "value": dec_rate,
        })
    return rows, issues


def collect_frankfurter(*, from_date: date | None = None, to_date: date | None = None, source_url: str | None = None):
    """Fetch, retain raw JSON, and idempotently publish Frankfurter USD/VND reference rates."""
    today_ict = timezone.now().astimezone(VIETNAM_TZ).date()
    start = from_date or date(2026, 9, 1)
    end = to_date or today_ict
    if start > end:
        raise ValueError("from_date must be <= to_date")
    url = source_url or build_frankfurter_range_url(start, end)

    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [FRANKFURTER_LOCK_KEY])
        locked = cursor.fetchone()[0]
        if not locked:
            raise RuntimeError("A Frankfurter collection is already running")
        try:
            source, _ = Source.objects.get_or_create(
                code=FRANKFURTER_SOURCE_CODE,
                defaults={"name": FRANKFURTER_SOURCE_NAME},
            )
            run = CollectionRun.objects.create(source=source, source_url=url)
            try:
                resp = requests.get(
                    url,
                    headers={"Accept": "application/json", "User-Agent": "CafeFlow-Market-BI/1.0"},
                    timeout=(5, 20),
                )
                run.http_status = resp.status_code
                run.save(update_fields=["http_status"])
                resp.raise_for_status()
                payload = resp.content
                if len(payload) > MAX_RESPONSE_BYTES:
                    raise ValueError("Frankfurter response exceeds 2 MiB limit")

                run.collected_at = timezone.now()
                run.raw_document, _ = RawDocument.objects.get_or_create(
                    source=source,
                    source_url=url,
                    content_hash=sha256(payload).hexdigest(),
                    defaults={"payload": payload, "first_collected_at": run.collected_at},
                )
                rows, issues = parse_frankfurter_rates(payload, as_of_date=today_ict)
                run.rows_received = len(rows) + len(issues)
                run.rejected_count = len(issues)
                if issues:
                    QualityIssue.objects.bulk_create(
                        QualityIssue(run=run, line=line, reason=reason[:200])
                        for line, reason in issues
                    )
                publish_frankfurter_rates(run, rows)
            except Exception as error:
                run.status = CollectionRun.Status.FAILED
                run.error = f"{type(error).__name__}: {error}"[:2000]
                run.finished_at = timezone.now()
                run.save(update_fields=[
                    "status", "error", "finished_at", "rows_received", "rejected_count",
                    "http_status", "collected_at", "raw_document",
                ])
                raise
            return run
        finally:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [FRANKFURTER_LOCK_KEY])


def publish_frankfurter_rates(run: CollectionRun, rows: list[dict]) -> None:
    created = 0
    updated = 0
    unchanged = 0
    with transaction.atomic():
        for row in rows:
            current = ExchangeRateObservation.objects.select_for_update().filter(
                source=run.source,
                currency_code=row["currency_code"],
                rate_type=row["rate_type"],
                effective_at=row["effective_at"],
                is_current=True,
            ).first()
            if current is None:
                ExchangeRateObservation.objects.create(
                    source=run.source,
                    run=run,
                    currency_code=row["currency_code"],
                    currency_name=row["currency_name"],
                    rate_type=row["rate_type"],
                    effective_at=row["effective_at"],
                    value=row["value"],
                    revision=1,
                    is_current=True,
                )
                created += 1
            elif current.value == row["value"]:
                unchanged += 1
            else:
                current.is_current = False
                current.save(update_fields=["is_current"])
                ExchangeRateObservation.objects.create(
                    source=run.source,
                    run=run,
                    currency_code=row["currency_code"],
                    currency_name=row["currency_name"],
                    rate_type=row["rate_type"],
                    effective_at=row["effective_at"],
                    value=row["value"],
                    revision=current.revision + 1,
                    is_current=True,
                )
                updated += 1

        run.created_count = created
        run.revised_count = updated
        run.unchanged_count = unchanged
        run.status = CollectionRun.Status.SUCCEEDED
        run.finished_at = timezone.now()
        run.save(update_fields=[
            "status", "finished_at", "rows_received", "rejected_count",
            "created_count", "revised_count", "unchanged_count",
            "collected_at", "raw_document",
        ])
