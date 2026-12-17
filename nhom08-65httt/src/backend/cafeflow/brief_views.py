from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, render
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from rest_framework import generics, serializers
from rest_framework.authentication import SessionAuthentication
from rest_framework.pagination import PageNumberPagination
from rest_framework.renderers import JSONRenderer

from market.models import MarketBrief

from .news_api import NewsAccess
from .news_read import can_read_news


NOTICE_LABELS = {
    "missing": "Chưa có quan sát hợp lệ tại mốc dữ liệu.",
    "missing_comparison": "Chưa đủ hai quan sát để tính biến động.",
    "previous_period": "Dùng dữ liệu gần nhất từ kỳ trước.",
    "stale": "Dữ liệu đã quá ngưỡng độ mới.",
    "threshold_unconfigured": "Chưa cấu hình ngưỡng độ mới.",
    "within_threshold": "Dữ liệu trong ngưỡng độ mới.",
    "no_news": "Chưa có tin hợp lệ trong kỳ.",
    "not_analyzed": "Tin trong kỳ chưa có phân tích AI thành công.",
    "no_approved_analysis": "Chưa có phân tích được phép đưa vào bản tin.",
    "no_alerts": "Chưa ghi nhận cảnh báo thị trường chung trong kỳ.",
    "limited": "Chỉ hiển thị 10 cảnh báo mới nhất trong kỳ.",
}


def _briefs():
    return MarketBrief.objects.order_by("-period_start", "-created_at", "-pk")


@never_cache
@require_safe
@login_required(login_url="brief-login")
def brief_list(request):
    if not can_read_news(request.user):
        return render(request, "cafeflow/brief_access.html", status=403)
    period = request.GET.get("period", "")
    if period and period not in MarketBrief.Period.values:
        raise Http404
    rows = _briefs().defer("snapshot")
    if period:
        rows = rows.filter(period=period)
    return render(request, "cafeflow/brief_list.html", {
        "page": Paginator(rows, 20).get_page(request.GET.get("page")),
        "period": period,
    })


VIETNAM_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def _vi_number(raw_value, *, signed=False, unit=""):
    try:
        val = Decimal(str(raw_value))
    except (InvalidOperation, ValueError, TypeError):
        return str(raw_value)
    sign = "+" if (signed and val > 0) else ("-" if val < 0 else "")
    abs_val = abs(val)
    if unit == "VND/USD" and abs_val == abs_val.to_integral_value():
        whole = f"{int(abs_val):,}".replace(",", ".")
        return f"{sign}{whole}"
    text = format(abs_val, "f")
    whole, dot, frac = text.partition(".")
    whole = f"{int(whole):,}".replace(",", ".")
    return f"{sign}{whole},{frac}" if dot and frac else f"{sign}{whole}"


def _format_age_vi(age, unit):
    if age is None or not unit:
        return None
    if unit != "giây":
        return f"{age} {unit}"
    total_seconds = max(0, int(age))
    days, rem = divmod(total_seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    parts = []
    if days:
        parts.append(f"{days} ngày")
    if hours:
        parts.append(f"{hours} giờ")
    if minutes or not parts:
        parts.append(f"{minutes} phút")
    return " ".join(parts[:2])


def _format_dt_vi(raw_val):
    if not raw_val:
        return ""
    text = str(raw_val)
    if len(text) == 10:
        try:
            return date.fromisoformat(text).strftime("%d/%m/%Y")
        except ValueError:
            return text
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is not None:
            dt = dt.astimezone(VIETNAM_TZ)
        return dt.strftime("%d/%m/%Y %H:%M (UTC+7)")
    except ValueError:
        return text


@never_cache
@require_safe
@login_required(login_url="brief-login")
def brief_detail(request, pk):
    if not can_read_news(request.user):
        return render(request, "cafeflow/brief_access.html", status=403)
    if not 0 < pk < 2**63:
        raise Http404
    brief = get_object_or_404(MarketBrief, pk=pk)
    metrics = [
        {
            **m,
            "display_value": _vi_number(
                m.get("value"),
                signed=(m.get("unit") == "%"),
                unit=m.get("unit", ""),
            ),
        }
        for m in brief.snapshot.get("metrics", [])
    ]
    notices = [
        {
            **row,
            "label": NOTICE_LABELS[row["code"]],
            "display_age": _format_age_vi(row.get("age"), row.get("unit")),
        }
        for row in brief.snapshot.get("notices", [])
    ]
    evidence = [
        {
            **item,
            "display_effective_at": _format_dt_vi(item.get("effective_at")),
            "display_collected_at": _format_dt_vi(item.get("collected_at")),
            "display_value": _vi_number(item["value"], unit=item.get("unit", "")) if item.get("value") is not None else None,
        }
        for item in brief.snapshot.get("evidence", [])
    ]
    return render(request, "cafeflow/brief_detail.html", {
        "brief": brief,
        "metrics": metrics,
        "notices": notices,
        "evidence": evidence,
    })


class BriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = MarketBrief
        fields = ("id", "period", "period_start", "period_end", "as_of", "created_at", "approval_status")


class BriefDetailSerializer(BriefSerializer):
    class Meta(BriefSerializer.Meta):
        fields = BriefSerializer.Meta.fields + ("snapshot_hash", "snapshot")


class BriefPagination(PageNumberPagination):
    page_size = 20


@method_decorator(never_cache, name="dispatch")
class BriefListAPI(generics.ListAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [NewsAccess]
    renderer_classes = [JSONRenderer]
    serializer_class = BriefSerializer
    pagination_class = BriefPagination

    def get_queryset(self):
        period = self.request.query_params.get("period")
        if period and period not in MarketBrief.Period.values:
            raise serializers.ValidationError({"period": "Use daily or weekly."})
        rows = _briefs().defer("snapshot")
        return rows.filter(period=period) if period else rows


@method_decorator(never_cache, name="dispatch")
class BriefDetailAPI(generics.RetrieveAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [NewsAccess]
    renderer_classes = [JSONRenderer]
    serializer_class = BriefDetailSerializer
    queryset = MarketBrief.objects.all()

    def get_object(self):
        if not 0 < self.kwargs["pk"] < 2**63:
            raise Http404
        return super().get_object()
