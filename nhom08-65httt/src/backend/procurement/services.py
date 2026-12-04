import json
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction

from cafeflow.procurement_inputs import ProcurementInputError, prepare_procurement_inputs

from .models import ScenarioSnapshot


class PlanVersionConflict(Exception):
    """The caller acted on an older version of the plan."""


def require_plan_version(plan, expected_plan_version):
    if plan.plan_version != expected_plan_version:
        raise PlanVersionConflict


class SnapshotEncoder(DjangoJSONEncoder):
    def default(self, value):
        if isinstance(value, Decimal):
            return format(value, "f")
        if isinstance(value, datetime):
            return value.isoformat()
        return super().default(value)


@transaction.atomic
def create_scenario(*, plans, plan_id, actor, expected_plan_version, **selectors):
    """Store the next snapshot using a queryset already scoped to the actor."""
    plan = plans.select_for_update().get(pk=plan_id)
    require_plan_version(plan, expected_plan_version)
    inputs = prepare_procurement_inputs(
        quantity_kg=plan.quantity_kg, budget_vnd=plan.budget_vnd, **selectors,
    )
    if inputs.price.commodity.casefold() != plan.commodity.casefold():
        raise ProcurementInputError(
            "price_commodity_mismatch", "Price must belong to the plan commodity.",
            field="price_observation_id" if selectors.get("price_observation_id") else "price_series_id",
        )

    snapshot = asdict(inputs)
    # The collector URL can contain credentials. Source and raw IDs preserve traceability.
    snapshot["price"]["trace"].pop("source_url")
    if snapshot["fx"] is not None:
        snapshot["fx"]["trace"].pop("source_url")
    snapshot["schema_version"] = "1.0"
    snapshot["plan"] = {"name": plan.name, "commodity": plan.commodity, "planned_for": plan.planned_for}
    snapshot = json.loads(json.dumps(snapshot, cls=SnapshotEncoder))

    previous = plan.scenarios.values_list("revision", flat=True).first()
    return ScenarioSnapshot.objects.create(
        plan=plan, created_by=actor, revision=(previous or 0) + 1,
        plan_version=plan.plan_version, snapshot=snapshot,
    )
