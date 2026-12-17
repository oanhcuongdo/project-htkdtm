from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime

from cafeflow.alert_records import (
    AlertMetric,
    AlertSourceRecord,
    AlertTarget,
    AlertType,
    NormalizedAlertEvidence,
)
from cafeflow.price_alerts import ThresholdStatus

DEDUP_KEY_VERSION = "1.0"

_ALLOWED_STREAM_KINDS: frozenset[str] = frozenset({"price", "fx", "news"})
_ALLOWED_CHANGE_METRICS: frozenset[str] = frozenset({"absolute", "percentage"})


@dataclass(frozen=True)
class AlertDedupResult:
    """Immutable deterministic dedup-key outcome without persistence or side effects."""

    alert_type: AlertType | None
    dedup_key: str | None
    reason_code: str
    dedup_version: str | None = None
    canonical_payload: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {
            "alert_type": self.alert_type.value if self.alert_type is not None else None,
            "dedup_key": self.dedup_key,
            "reason_code": self.reason_code,
            "dedup_version": self.dedup_version,
            "canonical_payload": self.canonical_payload,
        }


def _failure_result(
    *,
    alert_type: AlertType | None,
    reason_code: str,
) -> AlertDedupResult:
    return AlertDedupResult(
        alert_type=alert_type,
        dedup_key=None,
        reason_code=reason_code,
        dedup_version=None,
        canonical_payload=None,
    )


def _clean_non_empty_str(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    return stripped or None


def _encode_positive_int(value: object) -> tuple[list[object] | None, str | None]:
    if value is None:
        return None, "missing"
    if type(value) is not int or value <= 0:
        return None, "invalid_identifier"
    return ["int", value], None


def _encode_typed_id(value: object) -> tuple[list[object] | None, str | None]:
    if value is None:
        return None, "missing"
    if type(value) is int:
        if value <= 0:
            return None, "invalid_identifier"
        return ["int", value], None
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None, "missing"
        return ["str", stripped], None
    return None, "invalid_identifier"


def _extract_details_map(
    evidence: NormalizedAlertEvidence,
) -> tuple[dict[str, str | int | bool | None] | None, bool]:
    if not isinstance(evidence.metric, AlertMetric):
        return None, False
    details = evidence.metric.details
    if not isinstance(details, tuple):
        return None, False
    details_map: dict[str, str | int | bool | None] = {}
    for item in details:
        if not isinstance(item, tuple) or len(item) != 2 or not isinstance(item[0], str):
            return None, False
        details_map[item[0]] = item[1]
    return details_map, True


def _index_records_by_role(
    evidence: NormalizedAlertEvidence,
) -> tuple[dict[str, AlertSourceRecord] | None, bool]:
    if not isinstance(evidence.records, tuple):
        return None, False
    by_role: dict[str, AlertSourceRecord] = {}
    for record in evidence.records:
        if not isinstance(record, AlertSourceRecord) or not isinstance(record.role, str):
            return None, False
        if record.role in by_role:
            return None, False
        by_role[record.role] = record
    return by_role, True


def _encode_observation_identity(
    record: AlertSourceRecord,
    *,
    require_revision: bool,
) -> tuple[dict[str, object] | None, str | None]:
    obs_enc, obs_err = _encode_positive_int(record.observation_id)
    if obs_err is not None:
        return None, "missing_observation" if obs_err == "missing" else obs_err

    if record.revision is None:
        if require_revision:
            return None, "missing_revision"
        rev_enc: list[object] | None = None
    else:
        rev_enc, rev_err = _encode_positive_int(record.revision)
        if rev_err is not None:
            return None, rev_err

    return {"observation_id": obs_enc, "revision": rev_enc}, None


def _validate_pair_records(
    records_by_role: dict[str, AlertSourceRecord],
) -> tuple[dict[str, object] | None, dict[str, object] | None, str | None]:
    curr = records_by_role.get("current")
    if curr is None:
        return None, None, "missing_observation"
    prev = records_by_role.get("previous")
    if prev is None:
        return None, None, "missing_previous_observation"

    curr_enc, curr_err = _encode_observation_identity(curr, require_revision=True)
    if curr_err is not None or curr_enc is None:
        return None, None, curr_err

    prev_enc, prev_err = _encode_observation_identity(prev, require_revision=True)
    if prev_err is not None or prev_enc is None:
        return None, None, prev_err

    if curr.observation_id == prev.observation_id:
        return None, None, "invalid_observation_pair"

    if curr.effective_at is not None and prev.effective_at is not None:
        try:
            curr_date = date.fromisoformat(curr.effective_at[:10])
            prev_date = date.fromisoformat(prev.effective_at[:10])
        except (TypeError, ValueError):
            return None, None, "invalid_observation_pair"
        if prev_date >= curr_date:
            return None, None, "invalid_observation_order"

    return curr_enc, prev_enc, None


def _extract_stream_scope(target: AlertTarget) -> tuple[dict[str, object] | None, str | None]:
    stream_kind = _clean_non_empty_str(target.stream_kind)
    if stream_kind is None:
        return None, "missing_stream"
    if stream_kind not in _ALLOWED_STREAM_KINDS:
        return None, "invalid_stream"

    source_code = _clean_non_empty_str(target.source_code)
    if source_code is None:
        return None, "missing_stream"

    stream: dict[str, object] = {
        "source_code": source_code,
        "stream_kind": stream_kind,
    }
    if stream_kind == "price":
        series_code = _clean_non_empty_str(target.series_code)
        if series_code is None:
            return None, "missing_stream"
        stream["series_code"] = series_code
    elif stream_kind == "fx":
        currency_code = _clean_non_empty_str(target.currency_code)
        rate_type = _clean_non_empty_str(target.rate_type)
        if currency_code is None or rate_type is None:
            return None, "missing_stream"
        stream["currency_code"] = currency_code
        stream["rate_type"] = rate_type
    return stream, None


def _normalize_expected_at(raw_expected_at: object) -> tuple[str | None, str | None]:
    cleaned = _clean_non_empty_str(raw_expected_at)
    if cleaned is None:
        return None, "missing_expected_period"
    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError:
        return None, "invalid_expected_period"
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None, "invalid_expected_period"
    return parsed.astimezone(UTC).isoformat(), None


def _build_scope(
    evidence: NormalizedAlertEvidence,
    details_map: dict[str, str | int | bool | None],
    records_by_role: dict[str, AlertSourceRecord],
) -> tuple[dict[str, object] | None, str | None]:
    alert_type = evidence.alert_type
    target = evidence.target

    if alert_type == AlertType.MARKET_PRICE_THRESHOLD:
        series_enc, series_err = _encode_positive_int(target.series_id)
        if series_err is not None:
            return None, "missing_series_id" if series_err == "missing" else series_err
        curr = records_by_role.get("current")
        if curr is None:
            return None, "missing_observation"
        curr_enc, curr_err = _encode_observation_identity(curr, require_revision=True)
        if curr_err is not None:
            return None, curr_err
        return {"series_id": series_enc, "observation": curr_enc}, None

    if alert_type == AlertType.MARKET_PRICE_THRESHOLD_CROSSING:
        series_enc, series_err = _encode_positive_int(target.series_id)
        if series_err is not None:
            return None, "missing_series_id" if series_err == "missing" else series_err
        curr_enc, prev_enc, pair_err = _validate_pair_records(records_by_role)
        if pair_err is not None:
            return None, pair_err
        return {"series_id": series_enc, "current": curr_enc, "previous": prev_enc}, None

    if alert_type == AlertType.MARKET_PRICE_CHANGE:
        series_enc, series_err = _encode_positive_int(target.series_id)
        if series_err is not None:
            return None, "missing_series_id" if series_err == "missing" else series_err
        change_metric = _clean_non_empty_str(details_map.get("change_metric"))
        if change_metric is None:
            return None, "missing_change_metric"
        if change_metric not in _ALLOWED_CHANGE_METRICS:
            return None, "invalid_change_metric"
        curr_enc, prev_enc, pair_err = _validate_pair_records(records_by_role)
        if pair_err is not None:
            return None, pair_err
        return {
            "series_id": series_enc,
            "change_metric": change_metric,
            "current": curr_enc,
            "previous": prev_enc,
        }, None

    if alert_type == AlertType.PROCUREMENT_BUDGET_EXCEEDED:
        plan_enc, plan_err = _encode_typed_id(target.plan_id)
        if plan_err is not None:
            return None, "missing_plan_id" if plan_err == "missing" else plan_err
        scenario_enc, scenario_err = _encode_typed_id(target.scenario_id)
        if scenario_err is not None:
            return None, "missing_snapshot_identity" if scenario_err == "missing" else scenario_err
        if target.scenario_revision is None:
            scenario_rev_enc: list[object] | None = None
        else:
            scenario_rev_enc, rev_err = _encode_positive_int(target.scenario_revision)
            if rev_err is not None:
                return None, rev_err
        return {
            "plan_id": plan_enc,
            "scenario_id": scenario_enc,
            "scenario_revision": scenario_rev_enc,
        }, None

    if alert_type == AlertType.DATA_QUALITY_STALE:
        stream_scope, stream_err = _extract_stream_scope(target)
        if stream_err is not None or stream_scope is None:
            return None, stream_err
        curr = records_by_role.get("current")
        if curr is None:
            return None, "missing_observation"
        curr_enc, curr_err = _encode_observation_identity(
            curr,
            require_revision=stream_scope["stream_kind"] != "news",
        )
        if curr_err is not None:
            return None, curr_err
        return {"stream": stream_scope, "observation": curr_enc}, None

    if alert_type == AlertType.DATA_QUALITY_MISSING:
        stream_scope, stream_err = _extract_stream_scope(target)
        if stream_err is not None or stream_scope is None:
            return None, stream_err
        expected_iso, exp_err = _normalize_expected_at(details_map.get("expected_at"))
        if exp_err is not None:
            return None, exp_err
        return {"stream": stream_scope, "expected_at": expected_iso}, None

    return None, "unsupported_alert_type"


def build_alert_dedup_key(evidence: NormalizedAlertEvidence) -> AlertDedupResult:
    """Compute an immutable, deterministic SHA-256 dedup key from NormalizedAlertEvidence."""
    if not isinstance(evidence, NormalizedAlertEvidence) or not isinstance(
        evidence.alert_type, AlertType
    ):
        return _failure_result(alert_type=None, reason_code="invalid_evidence")

    if not isinstance(evidence.target, AlertTarget):
        return _failure_result(alert_type=evidence.alert_type, reason_code="invalid_evidence")

    details_map, details_valid = _extract_details_map(evidence)
    records_by_role, records_valid = _index_records_by_role(evidence)
    if not details_valid or details_map is None or not records_valid or records_by_role is None:
        return _failure_result(alert_type=evidence.alert_type, reason_code="invalid_evidence")

    if evidence.status != ThresholdStatus.MET:
        return _failure_result(alert_type=evidence.alert_type, reason_code="not_actionable")

    rule_id = _clean_non_empty_str(evidence.rule_id)
    if rule_id is None:
        return _failure_result(alert_type=evidence.alert_type, reason_code="missing_rule_id")

    rule_version = _clean_non_empty_str(evidence.rule_version)
    if rule_version is None or rule_version.lower() == "unversioned":
        return _failure_result(alert_type=evidence.alert_type, reason_code="missing_rule_version")

    scope, scope_err = _build_scope(evidence, details_map, records_by_role)
    if scope_err is not None or scope is None:
        return _failure_result(alert_type=evidence.alert_type, reason_code=scope_err or "invalid_evidence")

    payload = {
        "v": DEDUP_KEY_VERSION,
        "alert_type": evidence.alert_type.value,
        "rule_id": rule_id,
        "rule_version": rule_version,
        "scope": scope,
    }
    canonical_payload = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )
    dedup_key = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()
    return AlertDedupResult(
        alert_type=evidence.alert_type,
        dedup_key=dedup_key,
        reason_code="dedup_key_generated",
        dedup_version=DEDUP_KEY_VERSION,
        canonical_payload=canonical_payload,
    )
