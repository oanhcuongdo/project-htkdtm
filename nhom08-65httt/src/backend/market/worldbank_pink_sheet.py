"""Importer for World Bank Commodity Price Data (Pink Sheet, CC BY 4.0) monthly coffee benchmarks."""

from __future__ import annotations

from datetime import date
from hashlib import sha256
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from market.models import (
    CollectionRun,
    PriceObservation,
    PriceSeries,
    RawDocument,
    Source,
)
from market.open_data_import import parse_worldbank_pink_sheet

WB_PINK_SHEET_SOURCE_CODE = "world_bank_pink_sheet"
WB_PINK_SHEET_SOURCE_NAME = "World Bank Commodity Price Data (Pink Sheet · CC BY 4.0)"
WB_PINK_SHEET_URL = "https://www.worldbank.org/en/research/commodity-markets"

SERIES_META = {
    "wb_coffee_arabica_monthly": {
        "name": "Coffee, Arabica — World Bank Benchmark (Tháng)",
        "commodity": "arabica",
        "market": "World Bank Pink Sheet (Global)",
    },
    "wb_coffee_robusta_monthly": {
        "name": "Coffee, Robusta — World Bank Benchmark (Tháng)",
        "commodity": "robustas",
        "market": "World Bank Pink Sheet (Global)",
    },
}


def import_worldbank_pink_sheet(
    xlsx_path: str | Path,
    *,
    min_month: date = date(2020, 1, 1),
    source_url: str = WB_PINK_SHEET_URL,
) -> CollectionRun:
    """Import monthly Arabica and Robusta nominal USD/kg benchmarks from World Bank Pink Sheet."""
    path = Path(xlsx_path)
    payload = path.read_bytes()
    rows = [r for r in parse_worldbank_pink_sheet(path) if r.effective_month >= min_month]

    now = timezone.now()
    with transaction.atomic():
        source, _ = Source.objects.get_or_create(
            code=WB_PINK_SHEET_SOURCE_CODE,
            defaults={"name": WB_PINK_SHEET_SOURCE_NAME},
        )
        raw_doc, _ = RawDocument.objects.get_or_create(
            source=source,
            source_url=source_url,
            content_hash=sha256(payload).hexdigest(),
            defaults={"payload": payload, "first_collected_at": now},
        )
        run = CollectionRun.objects.create(
            source=source,
            source_url=source_url,
            http_status=200,
            collected_at=now,
            raw_document=raw_doc,
            rows_received=len(rows),
        )

        series_by_code = {}
        for code, meta in SERIES_META.items():
            series, _ = PriceSeries.objects.get_or_create(
                source=source,
                code=code,
                defaults={
                    "name": meta["name"],
                    "commodity": meta["commodity"],
                    "price_type": PriceSeries.PriceType.MONTHLY_BENCHMARK,
                    "market": meta["market"],
                    "contract_code": "",
                    "currency": "USD",
                    "unit": "usd_per_kg",
                },
            )
            series_by_code[code] = series

        created = 0
        updated = 0
        unchanged = 0
        for row in rows:
            series = series_by_code[row.series_code]
            value = row.value_usd_per_kg.quantize(PriceObservation._meta.get_field("value").decimal_places and Decimal_q())
            current = PriceObservation.objects.select_for_update().filter(
                series=series,
                effective_date=row.effective_month,
                is_current=True,
            ).first()
            if current is None:
                PriceObservation.objects.create(
                    series=series,
                    run=run,
                    effective_date=row.effective_month,
                    value=value,
                    revision=1,
                    is_current=True,
                )
                created += 1
            elif current.value == value:
                unchanged += 1
            else:
                current.is_current = False
                current.save(update_fields=["is_current"])
                PriceObservation.objects.create(
                    series=series,
                    run=run,
                    effective_date=row.effective_month,
                    value=value,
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
            "status", "finished_at", "created_count", "revised_count", "unchanged_count",
        ])
        return run


def Decimal_q():
    from decimal import Decimal
    return Decimal("0.0001")
