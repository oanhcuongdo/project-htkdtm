from collections.abc import Mapping

from rest_framework import serializers

from .models import ALERT_PRIORITIES, ALERT_TYPES, AlertActionLog, AlertEvent, AlertStatus
from .workflow import allowed_transitions, can_assign


MAX_ID = 2**63 - 1


class AlertFilters(serializers.Serializer):
    status = serializers.ChoiceField(choices=AlertStatus.values, required=False)
    priority = serializers.ChoiceField(choices=ALERT_PRIORITIES, required=False)
    alert_type = serializers.ChoiceField(choices=ALERT_TYPES, required=False)
    assignee = serializers.IntegerField(min_value=1, max_value=MAX_ID, required=False)


class AlertAssigneeFilters(serializers.Serializer):
    q = serializers.CharField(max_length=150, required=False, allow_blank=True)


class AlertAssigneeSerializer(serializers.Serializer):
    id = serializers.IntegerField(source="pk")
    username = serializers.CharField(source="get_username")


class AlertSerializer(serializers.ModelSerializer):
    rule_id = serializers.CharField(source="rule.code")
    plan_id = serializers.IntegerField(source="scenario.plan_id", allow_null=True)
    snapshot_id = serializers.IntegerField(source="scenario_id", allow_null=True)
    assignee = serializers.SerializerMethodField()
    allowed_transitions = serializers.SerializerMethodField()
    can_assign = serializers.SerializerMethodField()
    actions_url = serializers.HyperlinkedIdentityField(view_name="alert-api-actions")

    class Meta:
        model = AlertEvent
        fields = (
            "id", "rule_id", "rule_version", "alert_type", "priority", "reason", "status", "version",
            "plan_id", "snapshot_id", "assignee", "allowed_transitions", "can_assign", "actions_url",
            "created_at", "updated_at",
        )

    def get_assignee(self, alert):
        assignment = getattr(alert, "assignment", None)
        return AlertAssigneeSerializer(assignment.assignee).data if assignment else None

    def get_allowed_transitions(self, alert):
        return allowed_transitions(alert, self.context["request"].user, is_admin=self.context["view"].is_admin)

    def get_can_assign(self, alert):
        return can_assign(alert, is_admin=self.context["view"].is_admin)


class AlertDetailSerializer(AlertSerializer):
    class Meta(AlertSerializer.Meta):
        fields = (*AlertSerializer.Meta.fields, "evidence")


class AlertHistoryUserSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    username = serializers.CharField(source="get_username", read_only=True)


class ActionLogSerializer(serializers.ModelSerializer):
    actor = AlertHistoryUserSerializer(read_only=True)
    from_assignee = AlertHistoryUserSerializer(read_only=True, allow_null=True)
    to_assignee = AlertHistoryUserSerializer(read_only=True, allow_null=True)

    class Meta:
        model = AlertActionLog
        fields = (
            "id", "actor_id", "actor", "kind", "request_id", "from_status", "to_status",
            "from_assignee_id", "from_assignee", "to_assignee_id", "to_assignee",
            "note", "alert_version", "created_at",
        )


class AlertHistorySerializer(serializers.ModelSerializer):
    alert_id = serializers.IntegerField(read_only=True)
    actor = AlertHistoryUserSerializer(read_only=True)
    from_assignee = AlertHistoryUserSerializer(read_only=True, allow_null=True)
    to_assignee = AlertHistoryUserSerializer(read_only=True, allow_null=True)

    class Meta:
        model = AlertActionLog
        fields = (
            "id", "alert_id", "actor", "kind", "from_status", "to_status",
            "from_assignee", "to_assignee", "note", "alert_version", "created_at",
        )


class ActionRequest(serializers.Serializer):
    request_id = serializers.UUIDField()
    expected_version = serializers.IntegerField(min_value=1, max_value=MAX_ID)
    note = serializers.CharField(max_length=1000, allow_blank=True, default="")

    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unexpected = data.keys() - self.fields.keys()
            if unexpected:
                raise serializers.ValidationError({name: ["This field is not writable."] for name in sorted(unexpected)})
        return super().to_internal_value(data)


class TransitionRequest(ActionRequest):
    status = serializers.ChoiceField(choices=AlertStatus.values)


class AssignmentRequest(ActionRequest):
    assignee_id = serializers.IntegerField(min_value=1, max_value=MAX_ID, allow_null=True)
