"""Import sanitized CafeFlow Nhom 8 demo data into an isolated PostgreSQL database."""
import base64
import json
import os
import sys
from pathlib import Path

import django


def _decode_bytes(row):
    out = {}
    for k, v in row.items():
        if isinstance(v, dict) and set(v.keys()) == {"__b64__"}:
            out[k] = base64.b64decode(v["__b64__"])
        else:
            out[k] = v
    return out


def _bulk_insert_missing(model, rows):
    if not rows:
        return 0
    existing = set(model.objects.filter(pk__in=[r["id"] for r in rows]).values_list("pk", flat=True))
    objs = [model(**_decode_bytes(r)) for r in rows if r["id"] not in existing]
    if objs:
        model.objects.bulk_create(objs, ignore_conflicts=True)
    return len(objs)


def main():
    json_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent / "demo_data_nhom8.json"
    if not json_path.exists():
        raise SystemExit(f"Khong tim thay file du lieu: {json_path}")

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "cafeflow.settings")
    django.setup()

    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group
    from django.core.management import call_command
    from django.db import connection, transaction

    from alerts.models import AlertActionLog, AlertEvent, AlertRule
    from market.models import (
        CollectionRun,
        ExchangeRateObservation,
        MarketBrief,
        NewsAnalysis,
        NewsAnalysisAttempt,
        NewsArticle,
        PriceObservation,
        PriceSeries,
        RawDocument,
        Source,
    )
    from procurement.models import PurchasePlan, ScenarioSnapshot

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    call_command("init_groups")
    User = get_user_model()
    admin_group = Group.objects.get(name="Admin")
    analyst_group = Group.objects.get(name="Analyst")

    admin_user, created_a = User.objects.get_or_create(username="review-admin", defaults={"is_active": True})
    if created_a:
        admin_user.set_unusable_password()
        admin_user.save()
    admin_user.groups.add(admin_group)

    analyst_user, created_an = User.objects.get_or_create(username="review-analyst", defaults={"is_active": True})
    if created_an:
        analyst_user.set_unusable_password()
        analyst_user.save()
    analyst_user.groups.add(analyst_group)

    users_by_role = {"admin": admin_user.pk, "analyst": analyst_user.pk}

    with transaction.atomic():
        _bulk_insert_missing(Source, data["sources"])
        _bulk_insert_missing(CollectionRun, data["collection_runs"])
        _bulk_insert_missing(RawDocument, data["raw_documents"])
        _bulk_insert_missing(PriceSeries, data["price_series"])
        _bulk_insert_missing(PriceObservation, data["price_observations"])
        _bulk_insert_missing(ExchangeRateObservation, data["fx_observations"])
        _bulk_insert_missing(NewsArticle, data["news_articles"])
        _bulk_insert_missing(NewsAnalysis, data["news_analyses"])
        _bulk_insert_missing(NewsAnalysisAttempt, data["news_analysis_attempts"])
        _bulk_insert_missing(MarketBrief, data["market_briefs"])

        plans = []
        for p in data["purchase_plans"]:
            row = dict(p)
            row["owner_id"] = users_by_role[row.pop("owner_role", "admin")]
            plans.append(row)
        _bulk_insert_missing(PurchasePlan, plans)

        snaps = []
        for s in data["scenario_snapshots"]:
            row = dict(s)
            row["created_by_id"] = users_by_role[row.pop("created_by_role", "admin")]
            snaps.append(row)
        _bulk_insert_missing(ScenarioSnapshot, snaps)

        _bulk_insert_missing(AlertRule, data["alert_rules"])

        events = []
        for e in data["alert_events"]:
            row = dict(e)
            row.pop("assigned_to_role", None)
            events.append(row)
        _bulk_insert_missing(AlertEvent, events)

        logs = []
        for l in data["alert_action_logs"]:
            row = dict(l)
            row["actor_id"] = users_by_role[row.pop("actor_role", "admin")]
            for key in ("from_assigned_to_role", "to_assigned_to_role"):
                row.pop(key, None)
            for key in ("from_assignee_role", "to_assignee_role"):
                if key in row:
                    r = row.pop(key)
                    row[key.replace("_role", "_id")] = users_by_role[r] if r else None
            logs.append(row)
        _bulk_insert_missing(AlertActionLog, logs)

        models_to_reset = (
            Source, CollectionRun, RawDocument, PriceSeries, PriceObservation,
            ExchangeRateObservation, NewsArticle, NewsAnalysis, NewsAnalysisAttempt,
            MarketBrief, PurchasePlan, ScenarioSnapshot, AlertRule, AlertEvent, AlertActionLog,
        )
        with connection.cursor() as cursor:
            for model in models_to_reset:
                table = model._meta.db_table
                cursor.execute(
                    "SELECT setval(pg_get_serial_sequence(%s, 'id'), COALESCE((SELECT MAX(id) FROM " + table + "), 1))",
                    [table],
                )

    print("=== IMPORT DEMO NHOM 8 THANH CONG ===")
    print(f"PriceObservation: {PriceObservation.objects.count()} (ICO + World Bank Pink Sheet)")
    print(f"ExchangeRateObservation: {ExchangeRateObservation.objects.count()} (Frankfurter)")
    print(f"NewsArticle: {NewsArticle.objects.count()} | NewsAnalysis: {NewsAnalysis.objects.count()} | MarketBrief: {MarketBrief.objects.count()}")
    print(f"PurchasePlan: {PurchasePlan.objects.count()} | ScenarioSnapshot: {ScenarioSnapshot.objects.count()}")
    print(f"AlertRule: {AlertRule.objects.count()} | AlertEvent: {AlertEvent.objects.count()} | AlertActionLog: {AlertActionLog.objects.count()}")


if __name__ == "__main__":
    main()
