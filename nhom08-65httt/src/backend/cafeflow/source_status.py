from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import F
from cafeflow.data_freshness import (
    calendar_age,
    elapsed_age,
    freshness_label,
    freshness_limit,
    freshness_status,
)
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation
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


def source_freshness_policy():
    ico_days = freshness_limit("CAFEFLOW_ASSISTANT_ICO_MAX_AGE_DAYS")
    vcb_hours = freshness_limit("CAFEFLOW_ASSISTANT_VCB_MAX_AGE_HOURS")
    return {
        "ico_max_age_days": ico_days,
        "vcb_max_age_hours": vcb_hours,
        "configured": ico_days is not None or vcb_hours is not None,
    }


def source_statuses(ico_price, reference):
    policy = source_freshness_policy()
    ico_threshold = policy["ico_max_age_days"]
    vcb_threshold = timedelta(hours=policy["vcb_max_age_hours"]) if policy["vcb_max_age_hours"] is not None else None
    # The BI SQL defines the most recent run by ID, independently of observation age.
    runs = {
        row["source_code"]: row
        for row in CollectionRun.objects.filter(source__code__in=("ico", "vietcombank"))
        .order_by("source__code", "-pk").distinct("source__code")
        .values("status", "started_at", source_code=F("source__code"), source_name=F("source__name"))
    }
    ico_effective = ico_price["effective_date"] if ico_price else None
    ico_age = calendar_age(reference, ico_effective) if ico_effective else None
    ico_f_status = freshness_status(ico_age, ico_threshold) if ico_age is not None else None
    ico_observation = {
        "effective": ico_effective,
        "collected_at": ico_price["collected_at"] if ico_price else None,
        "age": ico_age,
        "date_only": True,
        "freshness_status": ico_f_status,
        "freshness_label": freshness_label(ico_f_status) if ico_f_status else None,
        "threshold": ico_threshold,
    }

    rates = {
        row["rate_type"]: row
        for row in latest_exchange_rates().filter(currency_code="USD", value__gt=0)
        .values("rate_type", "effective_at", collected_at=F("run__collected_at"), source_name=F("source__name"))
    }
    fx_observations = []
    vcb_rate_types = (
        (ExchangeRateObservation.RateType.CASH_BUY, "Mua tiền mặt"),
        (ExchangeRateObservation.RateType.TRANSFER_BUY, "Mua chuyển khoản"),
        (ExchangeRateObservation.RateType.SELL, "Bán"),
    )
    for rate_type, label in vcb_rate_types:
        rate = rates.get(rate_type)
        fx_elapsed = elapsed_age(reference, rate["effective_at"]) if rate else None
        fx_f_status = freshness_status(fx_elapsed, vcb_threshold) if fx_elapsed is not None else None
        fx_observations.append({
            "label": label,
            "effective": rate["effective_at"] if rate else None,
            "collected_at": rate["collected_at"] if rate else None,
            "age": _observation_age(reference, rate["effective_at"]) if rate else None,
            "freshness_status": fx_f_status,
            "freshness_label": freshness_label(fx_f_status) if fx_f_status else None,
            "threshold": policy["vcb_max_age_hours"],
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
        {
            "name": "Giacaphe",
            "description": "Giá cà phê nội địa và kỳ hạn công bố lại",
            "status_note": "Nguồn đang tạm khóa thu thập tự động do chưa đủ quyền công bố.",
        },
        {
            "name": "Tin thị trường",
            "description": "Tin tức thị trường cà phê",
            "status_note": "Đã nhập ngoại tuyến các bản tin mở (NOAA & World Bank OKR); chưa bật collector RSS tự động.",
        },
    )


def open_data_source_cards():
    """Return status cards for newly integrated open/reference sources without altering overview query count."""
    fx_qs = ExchangeRateObservation.objects.filter(source__code="frankfurter", is_current=True)
    fx_latest = fx_qs.order_by("-effective_at", "-id").select_related("run", "source").first()
    wb_qs = PriceObservation.objects.filter(series__source__code="world_bank_pink_sheet", is_current=True)
    wb_latest = wb_qs.order_by("-effective_date", "-id").select_related("run", "series__source").first()
    return (
        {
            "name": fx_latest.source.name if fx_latest else "Frankfurter Reference FX (USD-pivot blend)",
            "frequency": "Hằng ngày",
            "description": "Tỷ giá tham chiếu USD/VND tổng hợp (MIT / ngân hàng trung ương), tách riêng với Vietcombank.",
            "count": fx_qs.count(),
            "effective": fx_latest.effective_at if fx_latest else None,
            "collected_at": fx_latest.run.collected_at if fx_latest else None,
            "status_text": "Đang hoạt động" if fx_latest else "Chưa có dữ liệu",
            "route": "exchange-rate-page",
        },
        {
            "name": wb_latest.series.source.name if wb_latest else "World Bank Commodity Price Data (Pink Sheet · CC BY 4.0)",
            "frequency": "Hằng tháng",
            "description": "Benchmark tháng Coffee Arabica & Robusta (USD/kg, CC BY 4.0); tách riêng với giá ngày ICO.",
            "count": wb_qs.count(),
            "effective": wb_latest.effective_date if wb_latest else None,
            "collected_at": wb_latest.run.collected_at if wb_latest else None,
            "status_text": "Đang hoạt động" if wb_latest else "Chưa có dữ liệu",
            "route": "price-page",
        },
    )
