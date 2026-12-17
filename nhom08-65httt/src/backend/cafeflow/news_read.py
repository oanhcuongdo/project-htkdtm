from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db.models import F, Q
from django.db.models.functions import TruncDate

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from cafeflow.data_freshness import VIETNAM_TIME_ZONE
from market.giacaphe_news import ALLOWED_ARTICLE_HOST, SOURCE_CODE
from market.models import NewsArticle
from market.news_permissions import permitted_excerpt

OPEN_EXCERPT_SOURCES = {"noaa_climate_gov", "world_bank_okr"}


def can_read_news(user):
    return user.is_authenticated and user.is_active and (
        user.is_superuser or user.groups.filter(name__in=(ADMIN_GROUP, ANALYST_GROUP)).exists()
    )


def readable_news():
    return NewsArticle.objects.filter(
        quality_status__in=NewsArticle.QualityStatus.values,
    ).exclude(source__code__iexact="TEST").select_related("source")


def news_rss_description(article):
    if settings.CAFEFLOW_GIACAPHE_RSS_DESCRIPTION_ENABLED and article.source.code == SOURCE_CODE:
        return article.rss_description
    return ""


def news_source_excerpt(article):
    return permitted_excerpt(article) if article.source.code in OPEN_EXCERPT_SOURCES else ""


def news_article_highlights(article):
    if settings.CAFEFLOW_GIACAPHE_ARTICLE_HIGHLIGHTS_ENABLED and article.source.code == SOURCE_CODE:
        return article.article_highlights
    return ""


def filter_news(articles, values):
    if q := values.get("q"):
        articles = articles.filter(Q(title__icontains=q))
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
_NEWS_ALLOWED_HOSTS = {
    SOURCE_CODE: frozenset({ALLOWED_ARTICLE_HOST}),
    "noaa_climate_gov": frozenset({"climate.gov", "www.climate.gov"}),
    "world_bank_okr": frozenset({"openknowledge.worldbank.org", "hdl.handle.net"}),
}


def news_source_url(news):
    url = news.original_url
    allowed_hosts = _NEWS_ALLOWED_HOSTS.get(news.source.code, frozenset())
    if not allowed_hosts:
        return None
    try:
        _NEWS_SOURCE_URL(url)
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except (ValidationError, ValueError):
        return None
    if not hostname or parsed.username is not None or port == 0:
        return None
    if parsed.scheme != "https" or not parsed.path or not any(
        hostname == allowed_host or hostname.endswith(f".{allowed_host}")
        for allowed_host in allowed_hosts
    ):
        return None
    return url
