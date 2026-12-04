from collections.abc import Mapping
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from cafeflow.procurement_inputs import SelectionMode
from market.models import ExchangeRateObservation

from .models import PurchasePlan, ScenarioSnapshot


MAX_ID = 2**63 - 1


class StrictFieldsMixin:
    def to_internal_value(self, data):
        if isinstance(data, Mapping):
            unexpected = data.keys() - {name for name, field in self.fields.items() if not field.read_only}
            if unexpected:
                raise serializers.ValidationError({
                    name: ["This field is not writable."] for name in sorted(unexpected)
                })
        return super().to_internal_value(data)


class PlanVersionSerializer(StrictFieldsMixin, serializers.Serializer):
    expected_plan_version = serializers.IntegerField(min_value=1, max_value=MAX_ID)


class PurchasePlanSerializer(StrictFieldsMixin, serializers.ModelSerializer):
    quantity_kg = serializers.DecimalField(max_digits=18, decimal_places=3, min_value=Decimal("0.001"))
    budget_vnd = serializers.DecimalField(max_digits=18, decimal_places=0, min_value=Decimal("1"))

    class Meta:
        model = PurchasePlan
        fields = (
            "id", "owner_id", "name", "commodity", "planned_for", "quantity_kg", "budget_vnd",
            "plan_version", "created_at", "updated_at",
        )
        read_only_fields = ("id", "owner_id", "plan_version", "created_at", "updated_at")


class PlanPatchSerializer(PurchasePlanSerializer):
    expected_plan_version = serializers.IntegerField(min_value=1, max_value=MAX_ID, write_only=True)

    class Meta(PurchasePlanSerializer.Meta):
        fields = (*PurchasePlanSerializer.Meta.fields, "expected_plan_version")


class ReferenceDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        try:
            parsed = parse_datetime(value) if isinstance(value, str) else None
        except (ValueError, OverflowError):
            parsed = None
        if parsed is None or timezone.is_naive(parsed):
            raise serializers.ValidationError("Use an ISO 8601 date and time with an explicit offset.")
        return parsed


class ScenarioCreateSerializer(PlanVersionSerializer):
    reference_at = ReferenceDateTimeField()
    selection_mode = serializers.ChoiceField(choices=list(SelectionMode), default=SelectionMode.HISTORICAL_REFERENCE)
    price_observation_id = serializers.IntegerField(min_value=1, max_value=MAX_ID, required=False)
    price_series_id = serializers.IntegerField(min_value=1, max_value=MAX_ID, required=False)
    fx_observation_id = serializers.IntegerField(min_value=1, max_value=MAX_ID, required=False)
    fx_rate_type = serializers.ChoiceField(choices=ExchangeRateObservation.RateType.values, required=False)
    max_price_age_days = serializers.IntegerField(min_value=0, max_value=36500, required=False)
    max_fx_age = serializers.DurationField(required=False, min_value=timedelta(0))


class ScenarioSnapshotSerializer(serializers.ModelSerializer):
    snapshot_id = serializers.IntegerField(source="pk")
    reference_cost_vnd = serializers.CharField(source="snapshot.cost.reference_cost_vnd")
    budget_delta_vnd = serializers.CharField(source="snapshot.cost.budget_delta_vnd")
    budget_delta_pct = serializers.CharField(source="snapshot.cost.budget_delta_pct")
    over_budget = serializers.BooleanField(source="snapshot.cost.over_budget")

    class Meta:
        model = ScenarioSnapshot
        fields = (
            "snapshot_id", "plan_id", "revision", "plan_version", "created_by_id", "created_at",
            "reference_cost_vnd", "budget_delta_vnd", "budget_delta_pct", "over_budget", "snapshot",
        )
