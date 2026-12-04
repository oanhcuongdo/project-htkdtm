from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import F
from cafeflow.data_freshness import calendar_age, elapsed_age
from market.models import CollectionRun, ExchangeRateObservation
from market.views import latest_exchange_rates


RUN_RESULTS = {
    CollectionRun.Status.RUNNING: ("running", "Đang chạy"),
    CollectionRun.Status.SUCCEEDED: ("success", "Thành công"),
    CollectionRun.Status.FAILED: ("failure", "Thất bại"),
}


def _observation_age(reference, effective_at):
    elapsed = elapsed_age(reference, effective_at)
    microseconds = elapsed // timedelta(microseconds=1)
    return (Decimal(microseconds) / 3_600_000_000).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _source_card(name, description, route, run, observations):
    result_style, result_text = RUN_RESULTS.get(
        run["status"] if run else None, ("unknown", "Chưa có lịch sử chạy")
    )
    return {
        "name": run["source_name"] if run else name,
        "description": description,
        "route": route,
        "run": run,
        "result_style": result_style,
        "result_text": result_text,
        "observations": observations,
        "has_data": any(item["effective"] is not None for item in observations),
    }


def source_statuses(ico_price, reference):
    # The BI SQL defines the most recent run by ID, independently of observation age.
    runs = {
        row["source_code"]: row
        for row in CollectionRun.objects.filter(source__code__in=("ico", "vietcombank"))
        .order_by("source__code", "-pk").distinct("source__code")
        .values("status", "started_at", source_code=F("source__code"), source_name=F("source__name"))
    }
    ico_effective = ico_price["effective_date"] if ico_price else None
    ico_observation = {
        "effective": ico_effective,
        "collected_at": ico_price["collected_at"] if ico_price else None,
        "age": calendar_age(reference, ico_effective) if ico_effective else None,
        "date_only": True,
    }

    rates = {
        row["rate_type"]: row
        for row in latest_exchange_rates().filter(currency_code="USD", value__gt=0)
        .values("rate_type", "effective_at", collected_at=F("run__collected_at"), source_name=F("source__name"))
    }
    fx_observations = []
    for rate_type, label in ExchangeRateObservation.RateType.choices:
        rate = rates.get(rate_type)
        fx_observations.append({
            "label": label,
            "effective": rate["effective_at"] if rate else None,
            "collected_at": rate["collected_at"] if rate else None,
            "age": _observation_age(reference, rate["effective_at"]) if rate else None,
        })

    return (
        _source_card(
            ico_price["source_name"] if ico_price else "ICO",
            "Giá chỉ báo Robustas", "price-page", runs.get("ico"), [ico_observation],
        ),
        _source_card(
            next(iter(rates.values()))["source_name"] if rates else "Vietcombank",
            "Tỷ giá USD/VND theo loại giao dịch", "exchange-rate-page",
            runs.get("vietcombank"), fx_observations,
        ),
        {"name": "Giacaphe", "description": "Giá cà phê nội địa và kỳ hạn công bố lại"},
        {"name": "Tin thị trường", "description": "Tin tức thị trường cà phê"},
    )
