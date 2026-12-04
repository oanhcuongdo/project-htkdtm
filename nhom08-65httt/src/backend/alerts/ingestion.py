import re

from django.db import transaction

from cafeflow.alert_priority import AlertPriority
from cafeflow.alert_records import EVIDENCE_SCHEMA_VERSION, AlertType, NormalizedAlertEvidence

from .models import DEDUP_PATTERN, AlertEvent


class AlertIngestionError(ValueError):
    """An evaluator output does not satisfy the event persistence contract."""


@transaction.atomic
def record_alert_event(*, rule, evidence: NormalizedAlertEvidence, priority, dedup_key, scenario=None):
    """Persist an actionable event for Huy's pipeline and return (event, created)."""
    if not isinstance(evidence, NormalizedAlertEvidence) or evidence.schema_version != EVIDENCE_SCHEMA_VERSION:
        raise AlertIngestionError("Expected supported normalized alert evidence.")
    if evidence.status != "met" or not evidence.is_actionable:
        raise AlertIngestionError("Only actionable evaluations can create events.")
    if not rule.pk or not rule.rule_version.strip() or rule.rule_version != rule.rule_version.strip():
        raise AlertIngestionError("Expected a stored rule with a nonempty rule version.")
    if (evidence.rule_id, evidence.rule_version, evidence.alert_type) != (rule.code, rule.rule_version, rule.alert_type):
        raise AlertIngestionError("Evidence rule, version and type must match the stored rule.")
    try:
        priority = AlertPriority(priority)
    except (TypeError, ValueError) as exc:
        raise AlertIngestionError("An actionable alert must have an explicit priority.") from exc
    if not isinstance(dedup_key, str) or not re.fullmatch(DEDUP_PATTERN, dedup_key):
        raise AlertIngestionError("Expected a canonical lowercase SHA-256 dedup key.")
    if not evidence.reason_code or len(evidence.reason_code) > 120:
        raise AlertIngestionError("Expected an evidence reason code of at most 120 characters.")

    if evidence.alert_type == AlertType.PROCUREMENT_BUDGET_EXCEEDED:
        target = evidence.target
        if (scenario is None or not scenario.pk
                or str(target.plan_id) != str(scenario.plan_id)
                or str(target.scenario_id) != str(scenario.pk)
                or target.scenario_revision not in (None, scenario.revision)):
            raise AlertIngestionError("Budget alert evidence must identify the stored plan and its exact snapshot.")
    elif scenario is not None:
        raise AlertIngestionError("Snapshots are only supplied for budget alerts.")

    payload = evidence.to_dict()
    # Collector URLs may include credentials. Run/raw IDs and hashes preserve the source trace.
    for record in payload["records"]:
        record["source_url"] = None

    scenario_id = scenario.pk if scenario else None
    event, created = AlertEvent.objects.get_or_create(
        dedup_key=dedup_key,
        defaults={
            "rule": rule,
            "rule_version": rule.rule_version,
            "alert_type": rule.alert_type,
            "priority": priority.value,
            "reason": evidence.reason_code,
            "evidence": payload,
            "scenario_id": scenario_id,
        },
    )
    if (event.rule_id, event.rule_version, event.alert_type, event.scenario_id) != (
        rule.pk, rule.rule_version, rule.alert_type, scenario_id,
    ):
        raise AlertIngestionError("Dedup key is already associated with another rule version or snapshot.")
    return event, created
