from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models

from cafeflow.alert_priority import AlertPriority
from cafeflow.alert_records import AlertType


ALERT_TYPES = [(kind.value, kind.value) for kind in AlertType]
ALERT_PRIORITIES = [(priority.value, priority.value) for priority in AlertPriority]
DEDUP_PATTERN = r"^[0-9a-f]{64}$"


class AlertStatus(models.TextChoices):
    OPEN = "open", "Open"
    IN_PROGRESS = "in_progress", "In progress"
    RESOLVED = "resolved", "Resolved"
    DISMISSED = "dismissed", "Dismissed"


class AlertRule(models.Model):
    code = models.SlugField(max_length=100)
    rule_version = models.CharField(max_length=40)
    name = models.CharField(max_length=160)
    alert_type = models.CharField(max_length=40, choices=ALERT_TYPES)
    configuration = models.JSONField(default=dict, blank=True)
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["code", "rule_version"], name="alert_rule_code_version_unique"),
            models.CheckConstraint(condition=~models.Q(rule_version=""), name="alert_rule_version_not_empty"),
            models.CheckConstraint(condition=models.Q(alert_type__in=[key for key, _ in ALERT_TYPES]),
                                   name="alert_rule_valid_type"),
        ]


class AlertEvent(models.Model):
    rule = models.ForeignKey(AlertRule, on_delete=models.PROTECT, related_name="events")
    rule_version = models.CharField(max_length=40)
    alert_type = models.CharField(max_length=40, choices=ALERT_TYPES)
    priority = models.CharField(max_length=6, choices=ALERT_PRIORITIES)
    reason = models.CharField(max_length=120)
    evidence = models.JSONField()
    dedup_key = models.CharField(max_length=64, unique=True, validators=[RegexValidator(DEDUP_PATTERN)])
    scenario = models.ForeignKey(
        "procurement.ScenarioSnapshot", on_delete=models.PROTECT, null=True, blank=True, related_name="alerts",
    )
    status = models.CharField(max_length=12, choices=AlertStatus.choices, default=AlertStatus.OPEN)
    version = models.PositiveBigIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["status", "-created_at"], name="alert_status_created_idx")]
        constraints = [
            models.CheckConstraint(condition=models.Q(version__gte=1), name="alert_event_version_positive"),
            models.CheckConstraint(condition=models.Q(dedup_key__regex=DEDUP_PATTERN), name="alert_event_dedup_shape"),
            models.CheckConstraint(condition=models.Q(status__in=AlertStatus.values), name="alert_event_valid_status"),
            models.CheckConstraint(condition=models.Q(priority__in=[key for key, _ in ALERT_PRIORITIES]),
                                   name="alert_event_valid_priority"),
            models.CheckConstraint(condition=models.Q(alert_type__in=[key for key, _ in ALERT_TYPES]),
                                   name="alert_event_valid_type"),
            models.CheckConstraint(
                condition=(
                    models.Q(alert_type=AlertType.PROCUREMENT_BUDGET_EXCEEDED.value, scenario__isnull=False)
                    | (~models.Q(alert_type=AlertType.PROCUREMENT_BUDGET_EXCEEDED.value)
                       & models.Q(scenario__isnull=True))
                ),
                name="alert_budget_requires_snapshot",
            ),
        ]


class AlertAssignment(models.Model):
    alert = models.OneToOneField(AlertEvent, on_delete=models.PROTECT, related_name="assignment")
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="alert_assignments")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    assigned_at = models.DateTimeField(auto_now=True)


class AlertActionKind(models.TextChoices):
    TRANSITION = "transition", "Transition"
    ASSIGNMENT = "assignment", "Assignment"


class AlertActionLog(models.Model):
    alert = models.ForeignKey(AlertEvent, on_delete=models.PROTECT, related_name="action_logs")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=12, choices=AlertActionKind.choices)
    request_id = models.UUIDField()
    from_status = models.CharField(max_length=12, choices=AlertStatus.choices)
    to_status = models.CharField(max_length=12, choices=AlertStatus.choices)
    from_assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")
    to_assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, related_name="+")
    note = models.CharField(max_length=1000, blank=True)
    alert_version = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-alert_version"]
        constraints = [
            models.UniqueConstraint(fields=["alert", "request_id"], name="alert_action_request_unique"),
            models.UniqueConstraint(fields=["alert", "alert_version"], name="alert_action_version_unique"),
            models.CheckConstraint(condition=models.Q(alert_version__gte=2), name="alert_action_version_valid"),
            models.CheckConstraint(
                condition=(
                    models.Q(kind=AlertActionKind.TRANSITION, from_assignee=models.F("to_assignee"))
                    | models.Q(kind=AlertActionKind.TRANSITION, from_assignee__isnull=True, to_assignee__isnull=True)
                    | models.Q(kind=AlertActionKind.ASSIGNMENT, from_status=models.F("to_status"))
                ),
                name="alert_action_change_kind",
            ),
        ]
