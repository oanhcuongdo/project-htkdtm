"""Versioned output contract for R10. Evidence verification belongs to CF-009D."""

NEWS_ANALYSIS_SCHEMA_VERSION = "1.0.0"

# These five groups follow the project proposal, section 10.
NEWS_TOPIC_LABELS = (
    ("supply_demand", "Cung cầu"),
    ("weather_crop", "Thời tiết/mùa vụ"),
    ("exports", "Xuất khẩu"),
    ("policy", "Chính sách"),
    ("other", "Yếu tố khác"),
)


def news_analysis_schema() -> dict[str, object]:
    """Return an independent Draft 2020-12 schema for one article."""
    nullable_text = {"type": ["string", "null"], "minLength": 1, "maxLength": 240}
    evidence_id = {"type": "string", "pattern": "^e[1-9][0-9]*$"}
    properties = {
        "schema_version": {"const": NEWS_ANALYSIS_SCHEMA_VERSION},
        "article_id": {"type": "string", "minLength": 1, "maxLength": 64},
        "relevant": {"type": ["boolean", "null"]},
        "topics": {
            "type": "array",
            "items": {"enum": [code for code, _ in NEWS_TOPIC_LABELS]},
            "uniqueItems": True,
            "maxItems": len(NEWS_TOPIC_LABELS),
        },
        "event_type": nullable_text,
        "assertion_kind": {"enum": ["reported_event", "reported_claim", None]},
        "commodity": nullable_text,
        "geography": nullable_text,
        "event_date": {"type": ["string", "null"], "format": "date"},
        "reported_value": nullable_text,
        "evidence": {
            "type": "array",
            "maxItems": 12,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["evidence_id", "source_field", "quote"],
                "properties": {
                    "evidence_id": evidence_id,
                    "source_field": {"enum": ["title", "excerpt"]},
                    "quote": {"type": "string", "minLength": 1, "maxLength": 400},
                },
            },
        },
        "market_impact_inference": {
            "type": ["object", "null"],
            "additionalProperties": False,
            "required": ["statement", "evidence_ids"],
            "properties": {
                "statement": {"type": "string", "minLength": 1, "maxLength": 400},
                "evidence_ids": {
                    "type": "array",
                    "minItems": 1,
                    "maxItems": 12,
                    "uniqueItems": True,
                    "items": evidence_id,
                },
            },
        },
        "uncertainty": {
            "type": "array",
            "maxItems": 8,
            "items": {"type": "string", "minLength": 1, "maxLength": 240},
        },
    }
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "CafeFlow News Analysis v1",
        "type": "object",
        "additionalProperties": False,
        "required": list(properties),
        "properties": properties,
        "if": {"properties": {"relevant": {"const": True}}},
        "then": {"properties": {"topics": {"minItems": 1}, "evidence": {"minItems": 1}}},
        "else": {
            "properties": {
                "topics": {"maxItems": 0},
                "evidence": {"maxItems": 0},
                **{
                    field: {"type": "null"}
                    for field in (
                        "event_type", "assertion_kind", "commodity", "geography",
                        "event_date", "reported_value", "market_impact_inference",
                    )
                },
            }
        },
    }
