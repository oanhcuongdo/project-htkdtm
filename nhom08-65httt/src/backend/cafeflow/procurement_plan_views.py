from decimal import Decimal
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from alerts.models import AlertRule
from alerts.pipeline import run_alert_rule
from crm_integration.models import store_organization
from market.models import ExchangeRateObservation
from procurement.models import PurchasePlan
from procurement.services import PlanVersionConflict, create_scenario, require_plan_version

from .alert_priority import (
    AlertPriority,
    AlertTypePriorityRule,
    PriorityEscalationRule,
    PriorityMetricField,
    PriorityPolicy,
)
from .alert_records import AlertType
from .price_conversion import PriceConversionError
from .procurement_cost import ProcurementCostError
from .procurement_forms import PurchasePlanEditForm, PurchasePlanForm, SavedScenarioForm
from .procurement_inputs import ProcurementInputError
from .procurement_views import ERROR_MESSAGES, _format_amount


_VERSION_MESSAGE = "Kế hoạch đã thay đổi. Mở lại phiên bản mới trước khi thử lại."
_PAGE_SIZE = 25
_BUDGET_ALERT_POLICY = PriorityPolicy(
    "procurement-ui-v1",
    (
        AlertTypePriorityRule(
            AlertType.PROCUREMENT_BUDGET_EXCEEDED,
            AlertPriority.MEDIUM,
            escalations=(
                PriorityEscalationRule(
                    PriorityMetricField.BUDGET_DELTA_PCT,
                    "gte",
                    Decimal("10"),
                    "percent",
                    AlertPriority.HIGH,
                ),
            ),
        ),
    ),
)


def _evaluate_budget_alerts(snapshot):
    """Evaluate active over-budget rules when a scenario snapshot is saved from the UI."""
    rule_ids = list(
        AlertRule.objects.filter(
            alert_type=AlertType.PROCUREMENT_BUDGET_EXCEEDED,
            enabled=True,
        ).values_list("pk", flat=True)
    )
    if not rule_ids:
        return
    evaluated_at = max(timezone.now(), snapshot.created_at)
    for rule_id in rule_ids:
        run_alert_rule(
            rule_id,
            evaluated_at=evaluated_at,
            priority_policy=_BUDGET_ALERT_POLICY,
            snapshot_id=snapshot.pk,
        )
_UNIT_LABELS = {
    "usd_cent_per_lb": "US cents/lb",
    "usd_cent_per_lb_futures": "US cents/lb",
    "usd_per_tonne": "USD/tấn",
    "vnd_per_kg": "VND/kg",
}
_SCENARIO_ERRORS = {
    **ERROR_MESSAGES,
    "price_commodity_mismatch": "Giá phải thuộc hàng hóa của kế hoạch.",
    "fx_not_applicable": "Giá bằng VND không cần tỷ giá. Hãy bỏ lựa chọn FX.",
}


def _apply_civicrm_organization(form, plan):
    if not form.civicrm_enabled:
        return
    contact = form.cleaned_data.get("civicrm_organization_id")
    if contact is None:
        plan.civicrm_organization = None
        return
    current = plan.civicrm_organization
    if current and current.civicrm_contact_id == contact["id"]:
        return
    plan.civicrm_organization = store_organization(contact)


def plan_access(view):
    """Use the same Admin/Analyst and owner scope as the plans API."""
    @never_cache
    @login_required(login_url="procurement-login")
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        user = request.user
        roles = set(user.groups.filter(name__in=(ADMIN_GROUP, ANALYST_GROUP)).values_list("name", flat=True))
        can_access_all = user.is_superuser or ADMIN_GROUP in roles
        if not user.is_active or (not can_access_all and ANALYST_GROUP not in roles):
            return render(request, "cafeflow/procurement_access.html", status=403)
        plans = PurchasePlan.objects.all()
        if not can_access_all:
            plans = plans.filter(owner=user)
        return view(request, *args, plans=plans, **kwargs)
    return wrapped


def _attach_plan_displays(plan):
    plan.quantity_display = _format_amount(plan.quantity_kg, 3, trim=True)
    plan.budget_display = _format_amount(plan.budget_vnd)
    return plan


@plan_access
@require_safe
def plan_list(request, *, plans):
    rows = plans.select_related("owner", "civicrm_organization").annotate(snapshot_count=Count("scenarios")).order_by("-pk")
    page = Paginator(rows, _PAGE_SIZE).get_page(request.GET.get("page"))
    for item in page:
        _attach_plan_displays(item)
    return render(request, "cafeflow/procurement_plan_list.html", {"page": page})


@plan_access
@require_safe
def plan_detail(request, pk, *, plans):
    plan = _attach_plan_displays(get_object_or_404(plans.select_related("owner", "civicrm_organization"), pk=pk))
    page = Paginator(plan.scenarios.all(), _PAGE_SIZE).get_page(request.GET.get("page"))
    return render(request, "cafeflow/procurement_plan_detail.html", {"plan": plan, "page": page})


@plan_access
@require_http_methods(["GET", "POST"])
def plan_create(request, *, plans):
    form = PurchasePlanForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            plan = form.save(commit=False)
            plan.owner = request.user
            _apply_civicrm_organization(form, plan)
            plan.save()
        return redirect("procurement-plan-detail", pk=plan.pk)
    return render(
        request, "cafeflow/procurement_plan_form.html", {"form": form},
        status=400 if request.method == "POST" else 200,
    )


@plan_access
@require_http_methods(["GET", "POST"])
def plan_edit(request, pk, *, plans):
    if request.method == "GET":
        plan = get_object_or_404(plans.select_related("civicrm_organization"), pk=pk)
        form = PurchasePlanEditForm(instance=plan, initial={"expected_plan_version": plan.plan_version})
        return render(request, "cafeflow/procurement_plan_form.html", {"form": form, "plan": plan})

    status = 400
    with transaction.atomic():
        plan = get_object_or_404(plans.select_for_update(), pk=pk)
        form = PurchasePlanEditForm(request.POST, instance=plan)
        if form.is_valid():
            try:
                require_plan_version(plan, form.cleaned_data["expected_plan_version"])
            except PlanVersionConflict:
                form.add_error(None, _VERSION_MESSAGE)
                status = 409
            else:
                plan.plan_version += 1
                plan = form.save(commit=False)
                _apply_civicrm_organization(form, plan)
                plan.save()
                return redirect("procurement-plan-detail", pk=plan.pk)
    return render(request, "cafeflow/procurement_plan_form.html", {"plan": plan, "form": form}, status=status)


@plan_access
@require_http_methods(["GET", "POST"])
def scenario_create(request, pk, *, plans):
    plan = get_object_or_404(plans, pk=pk)
    submitted = request.method == "POST"
    form = SavedScenarioForm(
        request.POST if submitted else None, commodity=plan.commodity,
        initial={"expected_plan_version": plan.plan_version},
    )
    status = 400 if submitted else 200
    if submitted and form.is_valid():
        try:
            snapshot = create_scenario(
                plans=plans, plan_id=plan.pk, actor=request.user,
                expected_plan_version=form.cleaned_data["expected_plan_version"], **form.selectors(),
            )
        except PurchasePlan.DoesNotExist as error:
            raise Http404 from error
        except PlanVersionConflict:
            form.add_error(None, _VERSION_MESSAGE)
            status = 409
        except (ProcurementInputError, ProcurementCostError, PriceConversionError) as error:
            field = getattr(error, "field", None)
            message = _SCENARIO_ERRORS.get(error.code, "Kiểm tra lại dữ liệu đã chọn.")
            form.add_error(field if field in form.fields else None, message)
            if error.code in ("price_not_found", "fx_not_found"):
                status = 404
        else:
            _evaluate_budget_alerts(snapshot)
            return redirect("procurement-snapshot-detail", pk=plan.pk, snapshot_id=snapshot.pk)
    return render(
        request, "cafeflow/procurement.html",
        {"plan": plan, "form": form, "has_prices": form.fields["price_series_id"].queryset.exists()},
        status=status,
    )


@plan_access
@require_safe
def snapshot_detail(request, pk, snapshot_id, *, plans):
    plan = get_object_or_404(plans, pk=pk)
    row = get_object_or_404(plan.scenarios.all(), pk=snapshot_id)
    saved = row.snapshot
    cost = saved["cost"]
    price = saved["price"]
    fx = saved["fx"]
    amounts = {
        "quantity": _format_amount(Decimal(cost["quantity_kg"]), 3, trim=True),
        "price": _format_amount(Decimal(cost["reference_price_vnd_per_kg"]), 4, trim=True),
        "budget": _format_amount(Decimal(cost["budget_vnd"])),
        "total": _format_amount(Decimal(cost["reference_cost_vnd"])),
        "delta": _format_amount(Decimal(cost["budget_delta_vnd"])),
        "percentage": _format_amount(Decimal(cost["budget_delta_pct"]), 2),
        "original": _format_amount(Decimal(price["value"]), 4, trim=True),
    }
    display = {
        "reference_at": parse_datetime(saved["reference_at"]),
        "price_date": parse_date(price["effective_date"]),
        "unit": _UNIT_LABELS.get(price["unit"], price["unit"]),
    }
    if fx:
        rate_type = fx["rate_type"]
        if rate_type == "simulated":
            fx_rate_label = "Tỷ giá giả định [MO PHONG]"
        else:
            try:
                fx_rate_label = ExchangeRateObservation.RateType(rate_type).label
            except ValueError:
                fx_rate_label = str(rate_type)
        display.update(
            fx_value=_format_amount(Decimal(fx["value"]), 4, trim=True),
            fx_rate_label=fx_rate_label,
            fx_effective_at=parse_datetime(fx["effective_at"]),
            fx_reference_at=parse_datetime(saved["fx_reference_at"]),
        )
    return render(
        request, "cafeflow/procurement_snapshot.html",
        {"plan": plan, "row": row, "saved": saved, "amounts": amounts, "display": display},
    )
