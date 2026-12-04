from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP

from .models import AlertActionKind, AlertActionLog, AlertAssignment, AlertStatus


TRANSITIONS = {
    AlertStatus.OPEN: (AlertStatus.IN_PROGRESS, AlertStatus.DISMISSED),
    AlertStatus.IN_PROGRESS: (AlertStatus.RESOLVED, AlertStatus.DISMISSED),
    AlertStatus.RESOLVED: (),
    AlertStatus.DISMISSED: (),
}


class AlertActionError(Exception):
    def __init__(self, status, code, detail, field=None):
        super().__init__(detail)
        self.status = status
        self.code = code
        self.fields = {field: [detail]} if field else {}


def allowed_transitions(alert, actor, *, is_admin):
    if is_admin or (getattr(alert, "assignment", None) and alert.assignment.assignee_id == actor.pk):
        return TRANSITIONS[alert.status]
    return ()


def can_assign(alert, *, is_admin):
    return is_admin and bool(TRANSITIONS[alert.status])


def eligible_assignees():
    return get_user_model().objects.filter(is_active=True).filter(
        Q(is_superuser=True) | Q(groups__name__in=(ADMIN_GROUP, ANALYST_GROUP)),
    ).distinct()


def apply_locked_action(*, alert, actor, is_admin, kind, request_id, expected_version, note, **change):
    """Apply one action after the caller has locked the event and checked read access."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Alert actions require an active transaction and row lock.")

    if kind == AlertActionKind.ASSIGNMENT and not is_admin:
        raise AlertActionError(403, "permission_denied", "Only admins can assign alerts.")

    existing = alert.action_logs.filter(request_id=request_id).first()
    if existing:
        if (
            existing.actor_id != actor.pk or existing.kind != kind or existing.note != note
            or existing.alert_version != expected_version + 1
            or (kind == AlertActionKind.TRANSITION and existing.to_status != change["status"])
            or (kind == AlertActionKind.ASSIGNMENT and existing.to_assignee_id != change["assignee_id"])
        ):
            raise AlertActionError(409, "request_id_conflict", "This request ID was already used.", "request_id")
        return existing, False

    assignment = getattr(alert, "assignment", None)
    previous_assignee = assignment.assignee_id if assignment else None
    next_assignee = previous_assignee
    next_status = alert.status
    if not is_admin and previous_assignee != actor.pk:
        raise AlertActionError(403, "permission_denied", "Only the assignee can handle this alert.")
    if alert.version != expected_version:
        raise AlertActionError(409, "alert_version_conflict", "Reload the alert and retry.", "expected_version")

    if kind == AlertActionKind.TRANSITION:
        next_status = change["status"]
        if next_status not in allowed_transitions(alert, actor, is_admin=is_admin):
            raise AlertActionError(400, "invalid_transition", "This status transition is not allowed.", "status")
        if next_status in (AlertStatus.RESOLVED, AlertStatus.DISMISSED) and not note:
            raise AlertActionError(400, "note_required", "A note is required for this status.", "note")
    else:
        next_assignee = change["assignee_id"]
        if not can_assign(alert, is_admin=is_admin):
            raise AlertActionError(400, "assignment_closed", "A closed alert cannot be assigned.", "assignee_id")
        if next_assignee == previous_assignee:
            raise AlertActionError(400, "assignment_unchanged", "The assignee is unchanged.", "assignee_id")
        if next_assignee is None:
            assignment.delete()
        else:
            user = eligible_assignees().filter(pk=next_assignee).first()
            if user is None:
                raise AlertActionError(
                    400, "invalid_assignee", "Choose an active Admin, Analyst or superuser.", "assignee_id",
                )
            AlertAssignment.objects.update_or_create(alert=alert, defaults={"assignee": user, "assigned_by": actor})

    previous_status = alert.status
    alert.status = next_status
    alert.version += 1
    alert.save(update_fields=["status", "version", "updated_at"])
    action = AlertActionLog.objects.create(
        alert=alert, actor=actor, kind=kind, request_id=request_id, note=note,
        from_status=previous_status, to_status=next_status,
        from_assignee_id=previous_assignee, to_assignee_id=next_assignee, alert_version=alert.version,
    )
    return action, True
