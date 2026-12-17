"""Import and verification helpers for open-license news and World Bank Pink Sheet data."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from email.utils import parsedate_to_datetime
from pathlib import Path

import openpyxl
from django.db import transaction
from django.utils import timezone as dj_timezone

from market.models import CollectionRun, NewsArticle, RawDocument, Source
from market.news_permissions import excerpt_permission_digest

ALLOWED_OPEN_RIGHTS = ("ALLOWED",)
PINK_SHEET_PERIOD_RE = re.compile(r"^(\d{4})M(0[1-9]|1[0-2])$")


@dataclass(frozen=True)
class MonthlyBenchmarkRow:
    """One monthly coffee benchmark observation parsed from World Bank Pink Sheet."""

    series_code: str
    period_label: str
    effective_month: date
    value_usd_per_kg: Decimal


def parse_worldbank_pink_sheet(xlsx_path: str | Path) -> list[MonthlyBenchmarkRow]:
    """Parse Coffee Arabica and Robusta monthly nominal USD/kg series from Pink Sheet."""
    path = Path(xlsx_path)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        if "Monthly Prices" not in wb.sheetnames:
            raise ValueError("Missing 'Monthly Prices' sheet in World Bank Pink Sheet workbook")

        ws = wb["Monthly Prices"]
        rows_iter = ws.iter_rows(values_only=True)
        headers = None
        for idx, row in enumerate(rows_iter):
            if idx == 4:
                headers = list(row)
                break
        if not headers:
            raise ValueError("Unable to locate header row in 'Monthly Prices'")

        col_map: dict[str, int] = {}
        for col_idx, name in enumerate(headers):
            label = str(name or "").strip().lower()
            if label == "coffee, arabica":
                col_map["wb_coffee_arabica_monthly"] = col_idx
            elif label == "coffee, robusta":
                col_map["wb_coffee_robusta_monthly"] = col_idx

        if len(col_map) != 2:
            raise ValueError("Expected both 'Coffee, Arabica' and 'Coffee, Robusta' columns")

        results: list[MonthlyBenchmarkRow] = []
        # Skip units row (row index 5)
        for idx, row in enumerate(rows_iter):
            if idx == 0:
                continue
            period = str(row[0] or "").strip()
            match = PINK_SHEET_PERIOD_RE.match(period)
            if not match:
                continue
            eff_date = date(int(match.group(1)), int(match.group(2)), 1)
            for series_code, col_idx in col_map.items():
                raw_val = row[col_idx] if col_idx < len(row) else None
                if raw_val in (None, "", "…", "..."):
                    continue
                try:
                    dec_val = Decimal(str(raw_val).strip())
                except (InvalidOperation, ValueError) as exc:
                    raise ValueError(f"Invalid price '{raw_val}' at {period} for {series_code}") from exc
                if dec_val <= 0:
                    raise ValueError(f"Non-positive price '{dec_val}' at {period} for {series_code}")
                results.append(
                    MonthlyBenchmarkRow(
                        series_code=series_code,
                        period_label=period,
                        effective_month=eff_date,
                        value_usd_per_kg=dec_val,
                    )
                )
        return results
    finally:
        wb.close()


def _parse_published_at(value: str | None) -> datetime | None:
    if not value:
        return None
    raw = str(value).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", raw):
        return datetime.fromisoformat(raw).replace(tzinfo=timezone.utc)
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        dt = parsedate_to_datetime(raw)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _validate_open_record(rec: dict) -> None:
    required_rights = ("collect_right", "store_right", "display_right", "ai_right")
    for field in required_rights:
        if rec.get(field) not in ALLOWED_OPEN_RIGHTS:
            raise ValueError(f"Record {rec.get('case_id')} blocked on {field}={rec.get(field)!r}")
    permission_ref = rec.get("permission_ref")
    if not isinstance(permission_ref, str) or not permission_ref.strip() or len(permission_ref.strip()) > 200:
        raise ValueError(f"Record {rec.get('case_id')} has invalid permission_ref")
    raw_sha256 = rec.get("raw_sha256")
    if not isinstance(raw_sha256, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", raw_sha256):
        raise ValueError(f"Record {rec.get('case_id')} has invalid raw_sha256")
    for field in ("source_id", "original_url", "title", "raw_sha256", "content_excerpt"):
        if not str(rec.get(field) or "").strip():
            raise ValueError(f"Record {rec.get('case_id')} missing {field}")


@transaction.atomic
def import_verified_news_corpus(records: list[dict]) -> dict[str, CollectionRun]:
    """Idempotently import verified open-license news records grouped by source."""
    grouped: dict[str, list[dict]] = {}
    for rec in records:
        _validate_open_record(rec)
        grouped.setdefault(rec["source_id"], []).append(rec)

    runs: dict[str, CollectionRun] = {}
    now = dj_timezone.now()
    for source_code, items in grouped.items():
        publisher = items[0].get("publisher") or source_code
        source, _ = Source.objects.get_or_create(
            code=source_code,
            defaults={"name": publisher[:120]},
        )
        manifest_bytes = json.dumps(
            [
                {
                    "case_id": r.get("case_id"),
                    "split": r.get("split"),
                    "original_url": r["original_url"],
                    "permission_ref": r["permission_ref"].strip(),
                    "display_right": r["display_right"],
                    "raw_sha256": r["raw_sha256"].lower(),
                    "excerpt_digest": excerpt_permission_digest(
                        source_code, r["original_url"], r["raw_sha256"].lower(),
                        str(r["content_excerpt"])[:1200],
                    ),
                }
                for r in items
            ],
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
        manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()
        source_url = items[0]["original_url"][:500]
        raw_doc, _ = RawDocument.objects.get_or_create(
            source=source,
            source_url=source_url,
            content_hash=manifest_hash,
            defaults={"payload": manifest_bytes, "first_collected_at": now},
        )
        run = CollectionRun.objects.create(
            source=source,
            source_url=source_url,
            raw_document=raw_doc,
            collected_at=now,
            http_status=200,
            rows_received=len(items),
        )

        for rec in items:
            pub_dt = _parse_published_at(rec.get("published_at"))
            q_status = NewsArticle.QualityStatus.VALID if pub_dt else NewsArticle.QualityStatus.PARTIAL
            topic = str(rec.get("topic_hint") or "other")[:100]
            excerpt = str(rec["content_excerpt"])[:1200]
            content_hash = rec["raw_sha256"].lower()
            permission_ref = rec["permission_ref"].strip()
            permission_digest = excerpt_permission_digest(source_code, rec["original_url"], content_hash, excerpt)

            article = NewsArticle.objects.select_for_update().filter(
                source=source,
                original_url=rec["original_url"],
            ).first()
            if article is None:
                NewsArticle.objects.create(
                    source=source,
                    original_url=rec["original_url"],
                    title=rec["title"][:500],
                    published_at=pub_dt,
                    collected_at=now,
                    content_hash=content_hash,
                    quality_status=q_status,
                    topic=topic,
                    content_excerpt=excerpt,
                    excerpt_permission_ref=permission_ref,
                    excerpt_permission_digest=permission_digest,
                )
                run.created_count += 1
            elif article.content_hash == content_hash and article.content_excerpt == excerpt:
                article.collected_at = now
                if article.excerpt_permission_revoked:
                    article.save(update_fields=["collected_at"])
                else:
                    article.excerpt_permission_ref = permission_ref
                    article.excerpt_permission_digest = permission_digest
                    article.save(update_fields=["collected_at", "excerpt_permission_ref", "excerpt_permission_digest"])
                run.unchanged_count += 1
            else:
                article.title = rec["title"][:500]
                article.published_at = pub_dt
                article.collected_at = now
                article.content_hash = content_hash
                article.quality_status = q_status
                article.topic = topic
                article.content_excerpt = excerpt
                article.excerpt_permission_ref = permission_ref
                article.excerpt_permission_digest = permission_digest
                article.save(
                    update_fields=[
                        "title",
                        "published_at",
                        "collected_at",
                        "content_hash",
                        "quality_status",
                        "topic",
                        "content_excerpt",
                        "excerpt_permission_ref",
                        "excerpt_permission_digest",
                    ]
                )
                run.revised_count += 1

        run.status = CollectionRun.Status.SUCCEEDED
        run.finished_at = dj_timezone.now()
        run.save(
            update_fields=[
                "status",
                "finished_at",
                "created_count",
                "unchanged_count",
                "revised_count",
            ]
        )
        runs[source_code] = run

    return runs
