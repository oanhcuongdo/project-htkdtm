from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

from django.shortcuts import render
from django.db.models import F, Window
from django.db.models.functions import RowNumber
from django.utils import timezone
from rest_framework import generics, permissions, serializers
from rest_framework.pagination import PageNumberPagination

from market.models import ExchangeRateObservation, PriceObservation

VIETNAM_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
LB_TO_KG = Decimal("0.45359237")


def current_prices():
    return (
        PriceObservation.objects.filter(is_current=True)
        .select_related("series__source", "run__raw_document")
        .defer("run__raw_document__payload")
        .order_by("-effective_date", "series__code", "id")
    )


class PriceSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="series.source.code")
    source_name = serializers.CharField(source="series.source.name")
    source_url = serializers.URLField(source="run.source_url")
    collected_at = serializers.DateTimeField(source="run.collected_at")
    run_id = serializers.IntegerField(read_only=True)
    content_hash = serializers.CharField(source="run.raw_document.content_hash")
    series = serializers.CharField(source="series.code")
    series_name = serializers.CharField(source="series.name")
    commodity = serializers.CharField(source="series.commodity")
    price_type = serializers.CharField(source="series.price_type")
    market = serializers.CharField(source="series.market")
    contract_code = serializers.CharField(source="series.contract_code")
    currency = serializers.CharField(source="series.currency")
    unit = serializers.CharField(source="series.unit")

    class Meta:
        model = PriceObservation
        fields = (
            "id", "source", "source_name", "source_url", "collected_at", "content_hash",
            "run_id", "series", "series_name", "commodity", "price_type", "market",
            "contract_code", "currency", "unit", "effective_date", "value", "revision",
        )


class PricePagination(PageNumberPagination):
    page_size = 25


class PriceList(generics.ListAPIView):
    serializer_class = PriceSerializer
    pagination_class = PricePagination
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        prices = current_prices()
        for parameter, field in (
            ("source", "series__source__code"),
            ("series", "series__code"),
            ("price_type", "series__price_type"),
        ):
            if parameter in self.request.query_params:
                prices = prices.filter(**{field: self.request.query_params[parameter]})
        return prices


def _converted_ico_reference(prices):
    today_ict = timezone.now().astimezone(VIETNAM_TZ).date()
    ico_obs = (
        prices.filter(
            series__source__code="ico",
            series__commodity__in=("robusta", "robustas"),
            series__unit="usd_cent_per_lb",
            effective_date__lte=today_ict,
            value__gt=0,
        )
        .order_by("-effective_date", "-id")
        .first()
    )
    fx_obs = (
        latest_reference_exchange_rates()
        .filter(currency_code="USD", effective_at__lte=timezone.now(), value__gt=0)
        .first()
    )
    if not ico_obs or not fx_obs:
        return None
    vnd_per_kg = (((ico_obs.value / Decimal("100")) / LB_TO_KG) * fx_obs.value).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return {
        "ico": ico_obs,
        "fx": fx_obs,
        "vnd_per_kg": vnd_per_kg,
    }


def price_page(request):
    prices = current_prices()
    groups = [
        {
            "title": "Giá chỉ báo quốc tế (ICO)",
            "description": "Các mức chỉ báo hàng ngày của Tổ chức Cà phê Quốc tế (ICO), đơn vị US cents/lb.",
            "prices": prices.filter(series__price_type="indicator")[:25],
        },
        {
            "title": "Benchmark tháng (World Bank Pink Sheet · CC BY 4.0)",
            "description": "Giá tham chiếu bình quân tháng Coffee Arabica & Robusta (USD/kg) từ World Bank; tách riêng với giá ngày ICO.",
            "prices": prices.filter(series__price_type="monthly_benchmark")[:24],
        },
        {
            "title": "Giá nội địa",
            "description": "Giá bình quân và giá theo tỉnh, đơn vị VND/kg.",
            "prices": prices.filter(series__price_type="domestic")[:25],
        },
        {
            "title": "Giá kỳ hạn công bố lại",
            "description": "Giá Robusta London và Arabica New York do Giacaphe.com đăng lại; giữ nguyên đơn vị của từng sàn.",
            "prices": prices.filter(series__price_type="futures_republished")[:25],
        },
    ]
    return render(
        request,
        "market/prices.html",
        {"price_groups": groups, "converted_ico_reference": _converted_ico_reference(prices)},
    )


def latest_exchange_rates(source_code="vietcombank"):
    return (
        ExchangeRateObservation.objects.filter(source__code=source_code, is_current=True)
        .select_related("source", "run__raw_document")
        .defer("run__raw_document__payload")
        .annotate(
            latest_rank=Window(
                expression=RowNumber(),
                partition_by=["source_id", "currency_code", "rate_type"],
                order_by=[F("effective_at").desc(), F("id").desc()],
            )
        )
        .filter(latest_rank=1)
        .order_by("currency_code", "rate_type")
    )


def latest_reference_exchange_rates():
    return latest_exchange_rates(source_code="frankfurter").filter(
        rate_type=ExchangeRateObservation.RateType.REFERENCE
    )


def reference_exchange_rate_history(limit=30):
    return (
        ExchangeRateObservation.objects.filter(
            source__code="frankfurter",
            rate_type=ExchangeRateObservation.RateType.REFERENCE,
            is_current=True,
            value__gt=0,
        )
        .select_related("source", "run__raw_document")
        .defer("run__raw_document__payload")
        .order_by("-effective_at", "-id")[:limit]
    )


class ExchangeRateSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="source.code")
    source_name = serializers.CharField(source="source.name")
    source_url = serializers.URLField(source="run.source_url")
    collected_at = serializers.DateTimeField(source="run.collected_at")
    content_hash = serializers.SerializerMethodField()
    rate_type_label = serializers.CharField(source="get_rate_type_display")

    class Meta:
        model = ExchangeRateObservation
        fields = (
            "id", "source", "source_name", "source_url", "collected_at", "content_hash",
            "currency_code", "currency_name", "rate_type", "rate_type_label",
            "effective_at", "value", "revision",
        )

    def get_content_hash(self, observation):
        raw_document = observation.run.raw_document
        return (raw_document.content_hash or None) if raw_document else None


class ExchangeRateList(generics.ListAPIView):
    serializer_class = ExchangeRateSerializer
    pagination_class = None
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        source = self.request.query_params.get("source")
        rates = latest_exchange_rates(source_code=source) if source else latest_exchange_rates()
        currency = self.request.query_params.get("currency")
        rate_type = self.request.query_params.get("rate_type")
        if currency:
            rates = rates.filter(currency_code=currency.upper())
        if rate_type:
            rates = rates.filter(rate_type=rate_type)
        return rates


def exchange_rate_page(request):
    rows = {}
    for rate in latest_exchange_rates():
        row = rows.setdefault(rate.currency_code, {
            "currency_code": rate.currency_code,
            "currency_name": rate.currency_name,
            "cash_buy": None,
            "transfer_buy": None,
            "sell": None,
            "effective_at": rate.effective_at,
        })
        row[rate.rate_type] = rate
        if rate.effective_at > row["effective_at"]:
            row["effective_at"] = rate.effective_at
    reference_rates = list(latest_reference_exchange_rates())
    reference_history = list(reference_exchange_rate_history(limit=30))
    return render(
        request,
        "market/exchange_rates.html",
        {
            "rates": list(rows.values()),
            "reference_rates": reference_rates,
            "reference_history": reference_history,
        },
    )
