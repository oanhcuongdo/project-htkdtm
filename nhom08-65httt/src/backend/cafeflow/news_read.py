from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db.models import F, Q
from django.db.models.functions import TruncDate

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from cafeflow.data_freshness import VIETNAM_TIME_ZONE
from market.giacaphe_news import ALLOWED_ARTICLE_HOST, SOURCE_CODE
from market.models import NewsArticle


def can_read_news(user):
    return user.is_authenticated and user.is_active and (
        user.is_superuser or user.groups.filter(name__in=(ADMIN_GROUP, ANALYST_GROUP)).exists()
    )


def readable_news():
    return NewsArticle.objects.filter(
        quality_status__in=NewsArticle.QualityStatus.values,
    ).select_related("source")


def filter_news(articles, values, *, search_excerpt):
    if q := values.get("q"):
        search = Q(title__icontains=q)
        if search_excerpt:
            search |= Q(content_excerpt__icontains=q)
        articles = articles.filter(search)
    if source := values.get("source"):
        articles = articles.filter(source__code=source)
    if topic := values.get("topic"):
        articles = articles.filter(topic=topic)
    if "published_from" in values or "published_to" in values:
        articles = articles.alias(published_date=TruncDate("published_at", tzinfo=VIETNAM_TIME_ZONE))
        if "published_from" in values:
            articles = articles.filter(published_date__gte=values["published_from"])
        if "published_to" in values:
            articles = articles.filter(published_date__lte=values["published_to"])

    return articles.order_by(F("published_at").desc(nulls_last=True), "-collected_at", "-pk")


_NEWS_SOURCE_URL = URLValidator(schemes=["http", "https"])


def news_source_url(news):
    url = news.original_url
    try:
        _NEWS_SOURCE_URL(url)
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except (ValidationError, ValueError):
        return None
    if not hostname or parsed.username is not None or port == 0:
        return None
    if news.source.code == SOURCE_CODE and (
        parsed.scheme != "https"
        or not parsed.path
        or not (hostname == ALLOWED_ARTICLE_HOST or hostname.endswith(f".{ALLOWED_ARTICLE_HOST}"))
    ):
        return None
    return url
