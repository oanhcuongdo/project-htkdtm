from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from accounts.roles import ADMIN_GROUP
from cafeflow.news_read import can_read_news


def _render_preview(request, template_name, context=None):
    if not settings.DEBUG:
        raise Http404
    return render(request, template_name, context or {})


@require_GET
def preview_alerts(request):
    return _render_preview(request, "cafeflow/alerts.html")


@require_GET
@login_required(login_url="news-login")
def alerts_page(request):
    if not can_read_news(request.user):
        return render(request, "cafeflow/news_access.html", status=403)
    return render(request, "cafeflow/alerts.html")


@require_GET
def preview_alert_detail(request, alert_id):
    user = request.user
    can_manage_alerts = user.is_authenticated and user.is_active and (
        user.is_superuser or user.groups.filter(name=ADMIN_GROUP).exists()
    )
    return _render_preview(request, "cafeflow/alert_detail.html", {
        "alert_id": alert_id,
        "can_manage_alerts": can_manage_alerts,
    })


@require_GET
@login_required(login_url="news-login")
def alert_detail_page(request, alert_id):
    if not can_read_news(request.user):
        return render(request, "cafeflow/news_access.html", status=403)
    user = request.user
    can_manage_alerts = user.is_authenticated and user.is_active and (
        user.is_superuser or user.groups.filter(name=ADMIN_GROUP).exists()
    )
    return render(request, "cafeflow/alert_detail.html", {
        "alert_id": alert_id,
        "can_manage_alerts": can_manage_alerts,
    })


@require_GET
def preview_alert_history(request):
    return _render_preview(request, "cafeflow/alert_history.html")


@require_GET
@login_required(login_url="news-login")
def alert_history_page(request):
    if not can_read_news(request.user):
        return render(request, "cafeflow/news_access.html", status=403)
    return render(request, "cafeflow/alert_history.html")
