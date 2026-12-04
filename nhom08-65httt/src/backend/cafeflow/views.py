import logging
from decimal import Decimal

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import DatabaseError
from django.db.models import Count, F, Min, Window
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from cafeflow.news_api import NewsFilters
from cafeflow.news_read import can_read_news, filter_news, news_source_url, readable_news
from cafeflow.price_history import HISTORY_LIMIT, HISTORY_RANGES, history_chart, price_change as _price_change
from cafeflow.source_status import source_statuses
from market.models import PriceSeries
from market.views import current_prices


logger = logging.getLogger(__name__)


def overview(request):
    selected_range = request.GET.get("range", "30")

    if selected_range not in HISTORY_RANGES:
        selected_range = "30"

    ico_query = (
        current_prices()
        .filter(
            series__source__code="ico",
            series__code="robustas",
            series__price_type=PriceSeries.PriceType.INDICATOR,
            value__gt=0,
            value__lt=Decimal("10000000000"),
        )
        .order_by("-effective_date", "-pk")
        .values(
            "value",
            "effective_date",
            unit=F("series__unit"),
            currency=F("series__currency"),
            contract_code=F("series__contract_code"),
            source_name=F("series__source__name"),
            source_url=F("run__source_url"),
            collected_at=F("run__collected_at"),
        )
    )

    if selected_range == "all":
        ico_query = ico_query.annotate(
            history_total=Window(Count("pk")),
            history_start=Window(Min("effective_date")),
        )
        limit = HISTORY_LIMIT
    else:
        limit = int(selected_range)

    ico_prices = list(ico_query[:limit])
    latest = ico_prices[0] if ico_prices else None
    previous = ico_prices[1] if len(ico_prices) > 1 else None

    reference = timezone.now()

    return render(request, "cafeflow/overview.html", {
        "ico_price": latest,
        "ico_previous_price": previous,
        "ico_change": _price_change(
            latest["value"], previous["value"]
        ) if previous else None,
        "history_chart": history_chart(ico_prices, selected_range),
        "history_ranges": HISTORY_RANGES.items(),
        "history_range": selected_range,
        "source_statuses": source_statuses(latest, reference),
        "source_status_reference": reference,
    })


def _news_unavailable(request, template, **context):
    logger.warning("Market news data could not be loaded")
    return render(request, template, {
        **context,
        "load_error": "Chưa tải được dữ liệu tin thị trường. Vui lòng thử lại sau.",
    }, status=503)


def _news_metadata():
    return readable_news().only(
        "title", "topic", "published_at", "collected_at", "quality_status",
        "original_url", "source__code", "source__name",
    )


@never_cache
@require_safe
@login_required(login_url="news-login")
def news_list(request):
    if not can_read_news(request.user):
        return render(request, "cafeflow/news_access.html", status=403)

    filters = {
        key: request.GET.get(key, "").strip()
        for key in NewsFilters().fields
    }
    params = NewsFilters(data={key: value for key, value in filters.items() if value})
    context = {"filters": filters}
    if not params.is_valid():
        context["filter_error"] = "Kiểm tra từ khóa, nguồn, chủ đề và khoảng ngày đã chọn."
        return render(request, "cafeflow/news_list.html", context, status=400)

    articles = _news_metadata()
    filtered = filter_news(articles, params.validated_data, search_excerpt=False)
    try:
        page_obj = Paginator(filtered, 15).get_page(request.GET.get("page"))
        page_obj.object_list = list(page_obj.object_list)
        sources = list(articles.order_by("source__name", "source__code").values(
            value=F("source__code"), label=F("source__name"),
        ).distinct())
        topics = list(articles.exclude(topic="").order_by("topic").values(
            value=F("topic"), label=F("topic"),
        ).distinct())
    except DatabaseError:
        return _news_unavailable(request, "cafeflow/news_list.html", **context)

    return render(request, "cafeflow/news_list.html", {
        **context,
        "sources": sources,
        "topics": topics,
        "news_items": page_obj.object_list,
        "page_obj": page_obj,
    })


@never_cache
@require_safe
@login_required(login_url="news-login")
def news_detail(request, news_id):
    if not can_read_news(request.user):
        return render(request, "cafeflow/news_access.html", status=403)

    try:
        article = get_object_or_404(_news_metadata(), pk=news_id)
    except DatabaseError:
        return _news_unavailable(request, "cafeflow/news_detail.html")

    return render(request, "cafeflow/news_detail.html", {
        "news": article,
        "source_url": news_source_url(article),
    })
