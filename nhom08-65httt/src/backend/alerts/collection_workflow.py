"""Dispatch versioned database rules after a successful scheduled collection."""
import json
import os

from alerts.models import AlertRule
from alerts.pipeline import run_alert_rule
from cafeflow.alert_priority import AlertPriority, AlertTypePriorityRule, PriorityPolicy
from cafeflow.alert_records import AlertType
from market.giacaphe_news import FEED_URL
from market.models import PriceSeries


STREAMS = {
    "ico": ("ico", "price"),
    "vcb": ("vietcombank", "fx"),
    "giacaphe-price": ("giacaphe", "price"),
    "giacaphe-news": ("giacaphe", "news"),
}
PRICE_TYPES = {
    AlertType.MARKET_PRICE_THRESHOLD, AlertType.MARKET_PRICE_THRESHOLD_CROSSING, AlertType.MARKET_PRICE_CHANGE,
}
QUALITY_TYPES = {AlertType.DATA_QUALITY_STALE, AlertType.DATA_QUALITY_MISSING}
SCHEDULED_TYPES = PRICE_TYPES | QUALITY_TYPES


def collection_stream(run):
    source = run.source.code
    if source == "ico":
        return "ico"
    if source == "vietcombank":
        return "vcb"
    if source == "giacaphe":
        return "giacaphe-news" if run.source_url == FEED_URL else "giacaphe-price"
    return None


def _configured_rules(stream):
    config = json.loads(os.environ.get("N8N_ALERT_CONFIG") or "{}")
    if not isinstance(config, dict):
        raise ValueError("Alert configuration must be an object.")
    if not config:
        return [], None
    if config.keys() != {"policy_version", "priority_by_type", "rule_ids_by_stream"}:
        raise ValueError("Unexpected alert configuration fields.")
    version = config["policy_version"]
    priorities = config["priority_by_type"]
    targets = config["rule_ids_by_stream"]
    if (
        not isinstance(version, str) or not version or version.strip() != version or len(version) > 80
        or not isinstance(priorities, dict) or not isinstance(targets, dict) or targets.keys() - STREAMS.keys()
    ):
        raise ValueError("Invalid alert policy or stream map.")
    for ids in targets.values():
        if (
            not isinstance(ids, list) or len(ids) > 25
            or any(type(pk) is not int or not 0 < pk <= 2**63 - 1 for pk in ids)
            or len(set(ids)) != len(ids)
        ):
            raise ValueError("Invalid or duplicate alert rule IDs.")
    policy = PriorityPolicy(version, tuple(
        AlertTypePriorityRule(AlertType(kind), AlertPriority(priority)) for kind, priority in priorities.items()
    ))
    if any(item.alert_type not in SCHEDULED_TYPES for item in policy.rules):
        raise ValueError("Unsupported scheduled alert type.")
    ids = targets.get(stream, [])
    rules = AlertRule.objects.in_bulk(ids)
    if len(rules) != len(ids):
        raise ValueError("Unknown alert rule.")
    source, kind = STREAMS[stream]
    for rule in rules.values():
        configuration = rule.configuration
        if not isinstance(configuration, dict) or rule.alert_type not in priorities:
            raise ValueError("Missing alert priority or rule configuration.")
        if rule.alert_type in PRICE_TYPES:
            series_id = configuration.get("series_id")
            if (
                kind != "price" or type(series_id) is not int or not 0 < series_id <= 2**63 - 1
                or not PriceSeries.objects.filter(pk=series_id, source__code=source).exists()
            ):
                raise ValueError("Price rule does not match its stream.")
        elif configuration.get("source_code") != source or configuration.get("kind") != kind:
            raise ValueError("Quality rule does not match its stream.")
    return ids, policy


def evaluate_collection_alerts(run, stream):
    rule_ids, policy = _configured_rules(stream)
    results = []
    for rule_id in rule_ids:
        result = run_alert_rule(rule_id, evaluated_at=run.finished_at, priority_policy=policy)
        results.append({
            "rule_id": rule_id, "status": result.status, "reason_code": result.reason_code, "event_id": result.event_id,
        })
    return results
