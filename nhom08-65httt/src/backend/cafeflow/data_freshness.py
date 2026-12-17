"""Time and observation rules shared by procurement, overview and alerts."""

from datetime import UTC, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import F

from market.models import CollectionRun


VIETNAM_TIME_ZONE = ZoneInfo("Asia/Ho_Chi_Minh")


def vietnam_date(reference):
    return reference.astimezone(VIETNAM_TIME_ZONE).date()


def calendar_age(reference, effective_date):
    return (vietnam_date(reference) - effective_date).days


def elapsed_age(reference, effective_at):
    return reference.astimezone(UTC) - effective_at.astimezone(UTC)


def freshness_limit(setting_name):
    value = getattr(settings, setting_name, None)
    if isinstance(value, str) and value.isascii() and value.isdecimal() and len(value) <= 9:
        value = int(value)
    return value if type(value) is int and 0 <= value <= timedelta.max.days else None


def freshness_status(age, threshold):
    if threshold is None:
        return "threshold_unconfigured"
    return "stale" if age > threshold else "within_threshold"


def freshness_label(status):
    return {
        "within_threshold": "Trong ngưỡng",
        "stale": "Quá hạn",
        "threshold_unconfigured": "Chưa cấu hình ngưỡng",
    }.get(status, "Chưa cấu hình ngưỡng")


def valid_market_observations(query, source_path):
    # The upper bound also excludes PostgreSQL numeric NaN.
    return query.filter(
        is_current=True, value__gt=0, value__lt=Decimal("10000000000"),
        run__status=CollectionRun.Status.SUCCEEDED, run__source_id=F(source_path),
    )
