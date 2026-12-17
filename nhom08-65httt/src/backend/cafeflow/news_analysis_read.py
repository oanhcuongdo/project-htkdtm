from django.utils import timezone

from cafeflow.news_read import news_source_excerpt
from market.models import NewsAnalysis, NewsAnalysisAttempt

ANALYSIS_STATUS_LABELS = {
    "not_analyzed": "Chưa phân tích AI",
    "processing": "Đang phân tích AI",
    "failed": "Phân tích AI thất bại",
    "not_relevant": "Không liên quan (AI)",
    "uncertain": "Chưa chắc chắn (AI)",
    "succeeded": "Đã phân tích AI",
}


def _extract_evidence_quotes(raw_evidence):
    quotes = []
    if not isinstance(raw_evidence, list):
        return quotes
    for item in raw_evidence:
        if isinstance(item, dict):
            text = (item.get("quote") or item.get("text") or "").strip()
        elif isinstance(item, str):
            text = item.strip()
        else:
            text = ""
        if text:
            quotes.append(text)
    return quotes


def build_news_analysis_map(articles):
    article_list = list(articles)
    if not article_list:
        return {}

    hash_by_article = {
        article.pk: (article.content_hash or "")
        for article in article_list
    }
    analyses_by_article = {}
    for na in (
        NewsAnalysis.objects
        .filter(article_id__in=hash_by_article.keys())
        .order_by("article_id", "-id")
    ):
        expected_hash = hash_by_article.get(na.article_id, "")
        if expected_hash and na.content_hash == expected_hash and na.article_id not in analyses_by_article:
            analyses_by_article[na.article_id] = na

    if not analyses_by_article:
        return {}

    analysis_ids = [na.pk for na in analyses_by_article.values()]
    attempts_by_analysis = {}
    for attempt in (
        NewsAnalysisAttempt.objects
        .filter(analysis_id__in=analysis_ids)
        .order_by("analysis_id", "-number", "-id")
    ):
        if attempt.analysis_id not in attempts_by_analysis:
            attempts_by_analysis[attempt.analysis_id] = attempt

    return {
        article_id: (na, attempts_by_analysis.get(na.pk))
        for article_id, na in analyses_by_article.items()
    }


def _lookup_latest_analysis(article):
    if not getattr(article, "content_hash", ""):
        return None, None
    na = (
        NewsAnalysis.objects
        .filter(article_id=article.pk, content_hash=article.content_hash)
        .order_by("-id")
        .first()
    )
    if not na:
        return None, None
    attempt = (
        NewsAnalysisAttempt.objects
        .filter(analysis_id=na.pk)
        .order_by("-number", "-id")
        .first()
    )
    return na, attempt


def resolve_article_analysis(article, analysis_map=None):
    if analysis_map is not None:
        na, attempt = analysis_map.get(article.pk, (None, None))
    else:
        na, attempt = _lookup_latest_analysis(article)

    if not na or not attempt:
        return {
            "status": "not_analyzed",
            "status_label": ANALYSIS_STATUS_LABELS["not_analyzed"],
            "analysis": None,
        }

    if attempt.status == NewsAnalysisAttempt.Status.PROCESSING:
        return {
            "status": "processing",
            "status_label": ANALYSIS_STATUS_LABELS["processing"],
            "analysis": None,
        }

    if attempt.status != NewsAnalysisAttempt.Status.SUCCEEDED:
        return {
            "status": "failed",
            "status_label": ANALYSIS_STATUS_LABELS["failed"],
            "analysis": None,
        }

    result = attempt.result if isinstance(attempt.result, dict) else {}
    relevant = result.get("relevant")
    if relevant is True:
        status = "succeeded"
    elif relevant is False:
        status = "not_relevant"
    else:
        status = "uncertain"

    raw_quotes = _extract_evidence_quotes(result.get("evidence"))
    has_excerpt_permission = bool(news_source_excerpt(article))
    evidence_restricted = bool(raw_quotes) and not has_excerpt_permission
    evidence = raw_quotes if has_excerpt_permission else []

    topics = result.get("topics")
    uncertainty = result.get("uncertainty")
    finished_at = timezone.localtime(attempt.finished_at).isoformat() if attempt.finished_at else None

    return {
        "status": status,
        "status_label": ANALYSIS_STATUS_LABELS[status],
        "analysis": {
            "provider": na.provider,
            "model": na.model,
            "schema_version": na.schema_version,
            "prompt_version": na.prompt_version,
            "relevant": relevant,
            "topics": [str(item) for item in topics] if isinstance(topics, list) else [],
            "event_type": result.get("event_type"),
            "assertion_kind": result.get("assertion_kind"),
            "commodity": result.get("commodity"),
            "geography": result.get("geography"),
            "event_date": result.get("event_date"),
            "reported_value": result.get("reported_value"),
            "uncertainty": [str(item) for item in uncertainty] if isinstance(uncertainty, list) else [],
            "evidence_allowed": has_excerpt_permission,
            "evidence_restricted": evidence_restricted,
            "evidence": evidence,
            "attempt_number": attempt.number,
            "finished_at": finished_at,
        },
    }
