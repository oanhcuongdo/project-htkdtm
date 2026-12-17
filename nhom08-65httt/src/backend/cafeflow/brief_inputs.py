"""As-of market facts for daily and weekly briefs."""

from datetime import date, datetime, time, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import connection, transaction
from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone

from alerts.models import AlertEvent
from market.models import CollectionRun, ExchangeRateObservation, NewsAnalysisAttempt, NewsArticle, PriceSeries

from .data_freshness import (
    VIETNAM_TIME_ZONE, calendar_age, elapsed_age, freshness_status, valid_market_observations, vietnam_date,
)
from .news_analysis_schema import NEWS_TOPIC_LABELS
from .news_read import news_source_url
from .price_alerts import price_pair_as_of
from .price_history import price_change


PUBLIC_URL = URLValidator(schemes=["https"])
MAX_ITEMS = 10
ICO_SCOPE = dict(
    source__code="ico", code="robustas", price_type="indicator",
    currency="USD", unit="usd_cent_per_lb", contract_code="",
)
TOPICS = dict(NEWS_TOPIC_LABELS)


def _source_url(url, fallback, *, domain=None):
    try:
        PUBLIC_URL(url)
        parsed = urlsplit(url)
        if parsed.username is not None or parsed.port not in (None, 443):
            return fallback
        if domain and not (parsed.hostname == domain or parsed.hostname.endswith(f".{domain}")):
            return fallback
        # Vietcombank's public XML endpoint uses b to select a published table.
        query = ""
        if domain == "vietcombank.com.vn" and parsed.path == "/Usercontrols/TVPortal.TyGia/pXML.aspx":
            pairs = parse_qsl(parsed.query)
            query = urlencode([(key, value) for key, value in pairs if key == "b" and value == "10"][:1])
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, query, ""))
    except (ValidationError, ValueError, TypeError):
        return fallback


def _evidence(record_id, kind, source, url, effective_at, **trace):
    return {
        "id": f"{kind}-{record_id}",
        "kind": kind,
        "record_id": record_id,
        "source": source,
        "url": url,
        "effective_at": effective_at.isoformat() if effective_at else None,
        **trace,
    }


def _observation(row, kind, effective, source, domain, route):
    run = row.run
    unit = "US cents/lb" if kind == "price" else "VND/USD"
    scope = {"series_id": row.series_id} if kind == "price" else {"rate_type": row.rate_type}
    return _evidence(
        row.pk, kind, source, _source_url(run.source_url, reverse(route), domain=domain), effective,
        run_id=row.run_id, raw_id=run.raw_document_id, revision=row.revision,
        collected_at=run.collected_at.isoformat() if run.collected_at else None,
        value=format(row.value, "f"), unit=unit, **scope,
    )


def _finding(code, kind, label, evidence, metrics=()):
    return {"id": code, "kind": kind, "label": label, "evidence_ids": evidence, "metric_ids": list(metrics)}


def _market_rows(cutoff):
    series = PriceSeries.objects.filter(**ICO_SCOPE).first()
    prices = price_pair_as_of(series.pk, evaluated_at=cutoff) if series else (None, None)
    fx = valid_market_observations(
        ExchangeRateObservation.objects.filter(
            source__code="vietcombank", currency_code="USD", rate_type=ExchangeRateObservation.RateType.SELL,
            effective_at__lte=cutoff, run__started_at__lte=cutoff,
        ).filter(
            Q(run__finished_at__isnull=True) | Q(run__finished_at__lte=cutoff),
            Q(run__collected_at__isnull=True) | Q(run__collected_at__lte=cutoff),
        ),
        "source_id",
    ).select_related("run").defer("run__error").order_by("-effective_at", "-pk").first()
    fx_ref = valid_market_observations(
        ExchangeRateObservation.objects.filter(
            source__code="frankfurter", currency_code="USD", rate_type=ExchangeRateObservation.RateType.REFERENCE,
            effective_at__lte=cutoff, run__started_at__lte=cutoff,
        ).filter(
            Q(run__finished_at__isnull=True) | Q(run__finished_at__lte=cutoff),
            Q(run__collected_at__isnull=True) | Q(run__collected_at__lte=cutoff),
        ),
        "source_id",
    ).select_related("run").defer("run__error").order_by("-effective_at", "-pk").first()
    return (*prices, fx, fx_ref)


def _source_runs(cutoff):
    return CollectionRun.objects.filter(
        source__code__in=("ico", "vietcombank"), started_at__lte=cutoff,
    ).select_related("source").defer("error").order_by("source__code", "-pk").distinct("source__code")


def _news_rows(start, cutoff):
    return NewsAnalysisAttempt.objects.filter(
        status=NewsAnalysisAttempt.Status.SUCCEEDED, finished_at__lte=cutoff,
        analysis__article__published_at__range=(start, cutoff),
        analysis__article__collected_at__lte=cutoff,
        analysis__article__quality_status__in=("valid", "partial"),
        analysis__content_hash=F("analysis__article__content_hash"),
    )


def _collect_period_evidence(start, cutoff, *, price_max_age_days, fx_max_age, approved_ids):
    evidence, metrics, findings, notices = [], [], [], []

    def add_market(row, *, kind, effective, source, domain, route, key, label, unit):
        item = _observation(row, kind, effective, source, domain, route)
        evidence.append(item)
        metrics.append({"id": key, "label": label, "value": format(row.value, "f"), "unit": unit})
        findings.append(_finding(key, "fact", label, [item["id"]], [key]))
        return item["id"]

    current, previous, fx, fx_ref = _market_rows(cutoff)
    if current:
        current_id = add_market(
            current, kind="price", effective=current.effective_date, source="ICO", domain="ico.org",
            route="price-page", key="ico", label="Giá chỉ báo ICO Robustas", unit="US cents/lb",
        )
        age = calendar_age(cutoff, current.effective_date)
        notices.append({"scope": "ICO", "code": freshness_status(age, price_max_age_days), "age": age, "unit": "ngày"})
        if current.effective_date < vietnam_date(start):
            notices.append({"scope": "ICO", "code": "previous_period"})
        change = price_change(current.value, previous.value) if previous else None
        if change:
            item = _observation(previous, "price", previous.effective_date, "ICO", "ico.org", "price-page")
            evidence.append(item)
            metrics.append({"id": "ico_change", "label": "Biến động so với quan sát trước",
                            "value": format(change["percentage"], "f"), "unit": "%"})
            findings.append(_finding("ico_change", "fact", "Biến động giá chỉ báo ICO",
                                     [current_id, item["id"]], ["ico_change"]))
        else:
            notices.append({"scope": "ICO", "code": "missing_comparison"})
    else:
        notices.append({"scope": "ICO", "code": "missing"})

    if fx:
        add_market(fx, kind="fx", effective=fx.effective_at, source="Vietcombank", domain="vietcombank.com.vn",
                   route="exchange-rate-page", key="usd_sell", label="Vietcombank bán USD", unit="VND/USD")
        age = elapsed_age(cutoff, fx.effective_at)
        notices.append({"scope": "Vietcombank", "code": freshness_status(age, fx_max_age),
                        "age": age // timedelta(seconds=1), "unit": "giây"})
        if fx.effective_at < start:
            notices.append({"scope": "Vietcombank", "code": "previous_period"})
    else:
        notices.append({"scope": "Vietcombank", "code": "missing"})

    if fx_ref:
        add_market(fx_ref, kind="fx", effective=fx_ref.effective_at, source="Frankfurter", domain="frankfurter.dev",
                   route="exchange-rate-page", key="usd_reference", label="Frankfurter tham chiếu USD/VND",
                   unit="VND/USD")
        age = elapsed_age(cutoff, fx_ref.effective_at)
        notices.append({"scope": "Frankfurter", "code": freshness_status(age, fx_max_age),
                        "age": age // timedelta(seconds=1), "unit": "giây"})
        if fx_ref.effective_at < start:
            notices.append({"scope": "Frankfurter", "code": "previous_period"})

    for run in _source_runs(cutoff):
        if run.status != CollectionRun.Status.FAILED or (run.finished_at and run.finished_at > cutoff):
            continue
        source, route, domain = (
            ("ICO", "price-page", "ico.org") if run.source.code == "ico"
            else ("Vietcombank", "exchange-rate-page", "vietcombank.com.vn")
        )
        item = _evidence(run.pk, "run", source, _source_url(run.source_url, reverse(route), domain=domain),
                         run.started_at, finished_at=run.finished_at.isoformat() if run.finished_at else None)
        evidence.append(item)
        findings.append(_finding(item["id"], "review", f"Lần thu thập gần nhất của {source} thất bại", [item["id"]]))

    analyzed = _news_rows(start, cutoff)
    seen_articles = set()
    approved = analyzed.filter(pk__in=approved_ids).select_related("analysis__article__source").order_by(
        "-analysis__article__published_at", "-finished_at", "-pk",
    )
    for attempt in approved:
        result = attempt.result
        if not isinstance(result, dict) or result.get("relevant") is not True:
            continue
        kind = result.get("assertion_kind")
        if kind not in ("reported_event", "reported_claim"):
            continue
        article = attempt.analysis.article
        if article.pk in seen_articles:
            continue
        seen_articles.add(article.pk)
        url = _source_url(news_source_url(article), reverse("news-detail", args=[article.pk]))
        item = _evidence(attempt.pk, "news", article.source.name, url, article.published_at,
                         article_id=article.pk, content_hash=attempt.analysis.content_hash,
                         analyzed_at=attempt.finished_at.isoformat())
        evidence.append(item)
        topics = result.get("topics")
        labels = [TOPICS[topic] for topic in topics if isinstance(topic, str) and topic in TOPICS] if isinstance(topics, list) else []
        label = "Sự kiện do nguồn tin nêu" if kind == "reported_event" else "Nhận định của nguồn tin"
        if labels:
            label += " · " + ", ".join(labels)
        findings.append(_finding(item["id"], kind, label, [item["id"]]))
    if not seen_articles:
        articles = NewsArticle.objects.filter(
            published_at__range=(start, cutoff), collected_at__lte=cutoff, quality_status__in=("valid", "partial"),
        )
        code = "no_news"
        if articles.exists():
            code = "no_approved_analysis" if analyzed.exists() else "not_analyzed"
        notices.append({"scope": "Tin thị trường", "code": code})

    alerts = list(AlertEvent.objects.filter(
        scenario__isnull=True, created_at__range=(start, cutoff),
    ).order_by("-created_at", "-pk").only("id", "created_at", "priority", "rule_version")[:MAX_ITEMS + 1])
    for alert in alerts[:MAX_ITEMS]:
        item = _evidence(alert.pk, "alert", "CafeFlow", reverse("alert-api-detail", args=[alert.pk]),
                         alert.created_at, priority=alert.priority, rule_version=alert.rule_version)
        evidence.append(item)
        findings.append(_finding(item["id"], "review", "Rà soát cảnh báo thị trường đã ghi nhận", [item["id"]]))
    if not alerts:
        notices.append({"scope": "Cảnh báo", "code": "no_alerts"})
    elif len(alerts) > MAX_ITEMS:
        notices.append({"scope": "Cảnh báo", "code": "limited"})
    return {"evidence": evidence, "metrics": metrics, "findings": findings, "notices": notices}


def collect_brief_inputs(period, anchor_date, *, as_of, price_max_age_days=None, fx_max_age=None,
                         approved_news_attempt_ids=()):
    """Return one snapshot from PostgreSQL. Approval is scoped to specific analysis attempts."""
    if (period not in ("daily", "weekly") or type(anchor_date) is not date
            or not isinstance(as_of, datetime) or timezone.is_naive(as_of)):
        raise ValueError("Expected a daily/weekly period and an aware reference time")
    if price_max_age_days is not None and (type(price_max_age_days) is not int or price_max_age_days < 0):
        raise ValueError("Invalid price freshness threshold")
    if fx_max_age is not None and (not isinstance(fx_max_age, timedelta) or fx_max_age < timedelta(0)):
        raise ValueError("Invalid FX freshness threshold")
    approved_ids = tuple(dict.fromkeys(approved_news_attempt_ids))
    if len(approved_ids) > MAX_ITEMS or any(type(pk) is not int or not 0 < pk < 2**63 for pk in approved_ids):
        raise ValueError("Invalid approved news analysis IDs")
    if not transaction.get_autocommit():
        raise RuntimeError("Brief inputs require an independent read transaction")

    first = anchor_date - timedelta(days=anchor_date.weekday()) if period == "weekly" else anchor_date
    end = first + timedelta(days=7 if period == "weekly" else 1)
    start_at = datetime.combine(first, time.min, VIETNAM_TIME_ZONE)
    cutoff = min(as_of, datetime.combine(end, time.min, VIETNAM_TIME_ZONE) - timedelta(microseconds=1))
    if cutoff < start_at:
        raise ValueError("The requested period has not started at the reference time")
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        snapshots = _collect_period_evidence(start_at, cutoff, price_max_age_days=price_max_age_days,
                                             fx_max_age=fx_max_age, approved_ids=approved_ids)
    return {
        "period": period,
        "period_start": first.isoformat(),
        "period_end": (end - timedelta(days=1)).isoformat(),
        "as_of": cutoff.astimezone(VIETNAM_TIME_ZONE).isoformat(),
        "freshness_policy": {
            "price_max_age_days": price_max_age_days,
            "fx_max_age_microseconds": None if fx_max_age is None else fx_max_age // timedelta(microseconds=1),
        },
        **snapshots,
    }
