from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from .news_read import can_read_news


def dashboard_destination():
    configured = settings.CAFEFLOW_BI_DASHBOARD_URL.strip()
    if not configured or "\\" in configured:
        return None
    try:
        URLValidator(schemes=["http", "https"])(configured)
        parsed = urlsplit(configured)
        if parsed.username is not None or parsed.query or parsed.fragment:
            return None
        if parsed.scheme == "http" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
            return None
        if parsed.port == 0:
            return None
    except (ValidationError, ValueError):
        return None
    return configured


@never_cache
@require_safe
@login_required(login_url="bi-login")
def bi_home(request):
    if not can_read_news(request.user):
        return render(request, "cafeflow/bi_home.html", {"access_denied": True}, status=403)
    return render(request, "cafeflow/bi_home.html", {"dashboard_url": dashboard_destination()})
