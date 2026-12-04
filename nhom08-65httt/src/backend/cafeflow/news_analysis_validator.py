"""Deterministic R10 checks for one response and its original prompt input."""

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from .llm_service import InvalidJSONResponse, MAX_JSON_RESPONSE_CHARS, parse_json_object
from .news_analysis_schema import news_analysis_schema


@dataclass(frozen=True)
class NewsValidationIssue:
    code: str
    path: str


@dataclass(frozen=True)
class NewsValidationResult:
    error: NewsValidationIssue | None = None
    semantic_review: tuple[str, ...] = ()

    @property
    def valid(self) -> bool:
        return self.error is None


_SCHEMA = news_analysis_schema()
_JSON_TYPES = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_NUMBER = r"[+−-]?\d+(?:[.,]\d+)*(?:[eE][+-]?\d+)?"
_UNIT = r"%|(?:US cents/lb|VND/kg|USD/tấn|VND|USD|đồng|tấn|kg|lb|bao|triệu|nghìn|tons?|pounds?)\b"
_FIGURE = re.compile(rf"(?<!\d){_NUMBER}(?:\s*(?:{_UNIT}))?", re.IGNORECASE)
_EVENT_FIELDS = ("event_type", "assertion_kind", "commodity", "geography")


def _is_date(value: str) -> bool:
    if not _DATE.fullmatch(value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _schema_issue(value, spec, path: str) -> NewsValidationIssue | None:
    """Apply the keywords used by the versioned R10 schema."""
    allowed = spec.get("type")
    if isinstance(allowed, str):
        allowed = [allowed]
    if allowed and type(value) not in tuple(_JSON_TYPES[name] for name in allowed):
        return NewsValidationIssue("invalid_type", path)
    if "const" in spec and (
        type(value) is not type(spec["const"]) or value != spec["const"]
    ):
        code = "schema_version_mismatch" if path == "$.schema_version" else "invalid_value"
        return NewsValidationIssue(code, path)
    if "enum" in spec and value not in spec["enum"]:
        return NewsValidationIssue("unknown_topic" if path.startswith("$.topics[") else "invalid_value", path)
    if isinstance(value, str):
        if not spec.get("minLength", 0) <= len(value) <= spec.get("maxLength", len(value)):
            return NewsValidationIssue("invalid_length", path)
        if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
            return NewsValidationIssue("invalid_unicode", path)
        if "pattern" in spec and not re.fullmatch(spec["pattern"], value):
            return NewsValidationIssue("invalid_pattern", path)
        if spec.get("format") == "date" and not _is_date(value):
            return NewsValidationIssue("invalid_date", path)
    if isinstance(value, dict):
        props = spec.get("properties", {})
        for name in spec.get("required", ()):
            if name not in value:
                return NewsValidationIssue("required_field", f"{path}.{name}")
        if spec.get("additionalProperties") is False and value.keys() - props.keys():
            # Do not include arbitrary model-controlled keys in error output.
            return NewsValidationIssue("additional_property", path)
        for name, field_spec in props.items():
            if name in value and (issue := _schema_issue(value[name], field_spec, f"{path}.{name}")):
                return issue
    if isinstance(value, list):
        if not spec.get("minItems", 0) <= len(value) <= spec.get("maxItems", len(value)):
            return NewsValidationIssue("invalid_item_count", path)
        for index, item in enumerate(value):
            item_path = f"{path}[{index}]"
            if "items" in spec and (issue := _schema_issue(item, spec["items"], item_path)):
                return issue
            if spec.get("uniqueItems") and item in value[:index]:
                return NewsValidationIssue("duplicate_item", item_path)
    if "if" in spec:
        branch = "then" if _schema_issue(value, spec["if"], path) is None else "else"
        return _schema_issue(value, spec[branch], path)
    return None


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def _has_phrase(phrase: str, text: str) -> bool:
    before = r"(?<!\w)" if phrase[0].isalnum() else ""
    after = r"(?!\w)" if phrase[-1].isalnum() else ""
    return re.search(before + re.escape(phrase) + after, text) is not None


def _figures(text: str) -> set[str]:
    return {re.sub(r"\s+", "", match.group()).casefold() for match in _FIGURE.finditer(text)}


def _date_mentioned(iso_date: str, quotes: tuple[str, ...]) -> bool:
    day = date.fromisoformat(iso_date)
    variants = {iso_date}
    for d in {str(day.day), f"{day.day:02d}"}:
        for m in {str(day.month), f"{day.month:02d}"}:
            variants.update({f"ngày {d}/{m}/{day.year}", f"{d} tháng {m} năm {day.year}"})
    return any(_has_phrase(value, quote.casefold()) for value in variants for quote in quotes)


def _evidence_issue(payload: dict, sources: dict[str, str]) -> NewsValidationIssue | None:
    evidence = {}
    for index, ref in enumerate(payload["evidence"]):
        path = f"$.evidence[{index}]"
        label = ref["evidence_id"]
        if label in evidence:
            return NewsValidationIssue("duplicate_evidence_id", f"{path}.evidence_id")
        quote = _normalize(ref["quote"])
        if not quote:
            return NewsValidationIssue("empty_evidence", f"{path}.quote")
        if not _has_phrase(quote, sources[ref["source_field"]]):
            return NewsValidationIssue("quote_not_found", f"{path}.quote")
        evidence[label] = quote

    quotes = tuple(evidence.values())
    quote_figures = set().union(*(_figures(quote) for quote in quotes))
    event_date = payload["event_date"]
    if event_date is not None and not _date_mentioned(event_date, quotes):
        return NewsValidationIssue("event_date_not_supported", "$.event_date")
    if payload["reported_value"] is not None:
        value = _normalize(payload["reported_value"])
        if not value or not any(_has_phrase(value, quote) for quote in quotes):
            return NewsValidationIssue("reported_value_not_supported", "$.reported_value")
        if not _figures(value) <= quote_figures:
            return NewsValidationIssue("reported_value_not_supported", "$.reported_value")
    for name in _EVENT_FIELDS:
        value = payload[name]
        if value is not None:
            if not value.strip():
                return NewsValidationIssue("empty_field", f"$.{name}")
            if not _figures(_normalize(value)) <= quote_figures:
                return NewsValidationIssue("figure_not_supported", f"$.{name}")
    impacts = payload["market_impact_inference"]
    if impacts is not None:
        for index, label in enumerate(impacts["evidence_ids"]):
            if label not in evidence:
                return NewsValidationIssue(
                    "unknown_evidence_id", f"$.market_impact_inference.evidence_ids[{index}]"
                )
        if not impacts["statement"].strip():
            return NewsValidationIssue("empty_field", "$.market_impact_inference.statement")
        cited_figures = set().union(*(_figures(evidence[label]) for label in impacts["evidence_ids"]))
        if not _figures(_normalize(impacts["statement"])) <= cited_figures:
            return NewsValidationIssue("figure_not_supported", "$.market_impact_inference.statement")
    return None


def validate_news_analysis(
    response: str | dict[str, object], *, article_id: str, title: str, excerpt: str
) -> NewsValidationResult:
    """Check output against the exact article input used in the prompt.

    A valid result means deterministic checks passed. It still requires semantic
    review. Pass raw JSON, or the object from LLMService's strict parser.
    """
    if isinstance(response, dict):
        payload = response
    else:
        try:
            payload = parse_json_object(response)
        except InvalidJSONResponse as exc:
            return NewsValidationResult(NewsValidationIssue(exc.reason, "$"))
    if issue := _schema_issue(payload, _SCHEMA, "$"):
        return NewsValidationResult(issue)
    if isinstance(response, dict) and len(json.dumps(payload, ensure_ascii=False)) > MAX_JSON_RESPONSE_CHARS:
        return NewsValidationResult(NewsValidationIssue("response_too_large", "$"))
    if not isinstance(article_id, str) or not article_id or not all(
        isinstance(source, str) for source in (title, excerpt)
    ):
        return NewsValidationResult(NewsValidationIssue("invalid_source", "$"))
    if payload["article_id"] != article_id:
        return NewsValidationResult(NewsValidationIssue("article_mismatch", "$.article_id"))
    if payload["relevant"] is None and not any(item.strip() for item in payload["uncertainty"]):
        return NewsValidationResult(NewsValidationIssue("uncertainty_required", "$.uncertainty"))
    if issue := _evidence_issue(payload, {"title": _normalize(title), "excerpt": _normalize(excerpt)}):
        return NewsValidationResult(issue)
    source_figures = _figures(_normalize(title)) | _figures(_normalize(excerpt))
    for index, note in enumerate(payload["uncertainty"]):
        if not _figures(_normalize(note)) <= source_figures:
            return NewsValidationResult(
                NewsValidationIssue("figure_not_supported", f"$.uncertainty[{index}]")
            )
    review = ["relevance_and_topics", "claim_entailment_and_attribution"]
    if payload["market_impact_inference"] is not None:
        review.append("market_impact_inference")
    return NewsValidationResult(semantic_review=tuple(review))
