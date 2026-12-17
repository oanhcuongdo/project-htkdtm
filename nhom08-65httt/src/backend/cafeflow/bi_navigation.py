from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .news_read import can_read_news

BI_DASHBOARD_SPECS = (
    {
        "slug": "cafeflow-thi-truong",
        "title": "Thị trường cà phê",
        "description": "Giá ICO Robustas, biến động ngày, tuổi dữ liệu, tỷ giá và chủ đề tin.",
        "chart_count": 8,
        "icon": "market",
        "ready": True,
    },
    {
        "slug": "cafeflow-chat-luong-du-lieu",
        "title": "Chất lượng dữ liệu và Nguồn",
        "description": "Trạng thái thu thập, tổng hợp dòng hợp lệ/bị loại, lịch sử collector và chất lượng tin.",
        "chart_count": 9,
        "icon": "quality",
        "ready": True,
    },
    {
        "slug": "cafeflow-thu-mua-real",
        "title": "Thu mua và Cảnh báo",
        "description": "Theo dõi chi phí tham chiếu, ngân sách kế hoạch thu mua (KH01–KH03) và cảnh báo trên dữ liệu hợp nhất có kiểm soát RLS (bản DEMO giữ dự phòng tại cafeflow-thu-mua).",
        "chart_count": 7,
        "icon": "procurement",
        "ready": True,
        "status_label": "Sẵn sàng · RLS",
    },
)


def _validate_bi_url(raw_url: str) -> str | None:
    configured = (raw_url or "").strip()
    if not configured or "\\" in configured:
        return None
    try:
        URLValidator(schemes=["http", "https"])(configured)
        parsed = urlsplit(configured)
        if parsed.username is not None or parsed.password is not None or parsed.query or parsed.fragment:
            return None
        if parsed.scheme == "http" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
            return None
        if parsed.port == 0:
            return None
    except (ValidationError, ValueError):
        return None
    return configured


def bi_base_url() -> str | None:
    validated = _validate_bi_url(getattr(settings, "CAFEFLOW_BI_BASE_URL", ""))
    if validated is None:
        return None
    return validated.rstrip("/")


def dashboard_destination() -> str | None:
    explicit = _validate_bi_url(getattr(settings, "CAFEFLOW_BI_DASHBOARD_URL", ""))
    if explicit is not None:
        return explicit
    base = bi_base_url()
    if base is not None:
        return f"{base}/superset/dashboard/cafeflow-thi-truong/"
    return None


def bi_dashboards() -> list[dict[str, object]]:
    base = bi_base_url()
    if base is not None:
        items = []
        for spec in BI_DASHBOARD_SPECS:
            item = dict(spec)
            item["url"] = f"{base}/superset/dashboard/{spec['slug']}/" if spec["ready"] else None
            items.append(item)
        return items

    explicit = _validate_bi_url(getattr(settings, "CAFEFLOW_BI_DASHBOARD_URL", ""))
    if explicit is not None:
        return [
            {
                "slug": "default",
                "title": "Dashboard BI Superset",
                "description": "Liên kết dashboard cấu hình trực tiếp cho môi trường hiện tại.",
                "ready": True,
                "url": explicit,
            },
            {**BI_DASHBOARD_SPECS[2], "url": None},
        ]
    return []


@never_cache
@require_safe
@login_required(login_url="bi-login")
def bi_home(request):
    if not can_read_news(request.user):
        return render(request, "cafeflow/bi_home.html", {"access_denied": True}, status=403)
    return render(
        request,
        "cafeflow/bi_home.html",
        {
            "dashboard_url": dashboard_destination(),
            "bi_base_configured": bi_base_url() is not None,
            "dashboards": bi_dashboards(),
        },
    )
