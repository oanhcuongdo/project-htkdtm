from django.conf import settings
from django.db import models


class PurchasePlan(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    civicrm_organization = models.ForeignKey(
        "crm_integration.CivicrmOrganization",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="purchase_plans",
    )
    name = models.CharField(max_length=160)
    commodity = models.SlugField(max_length=40)
    planned_for = models.DateField()
    quantity_kg = models.DecimalField(max_digits=18, decimal_places=3)
    budget_vnd = models.DecimalField(max_digits=18, decimal_places=0)
    plan_version = models.PositiveBigIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity_kg__gt=0), name="plan_quantity_positive"),
            models.CheckConstraint(condition=models.Q(budget_vnd__gt=0), name="plan_budget_positive"),
            models.CheckConstraint(condition=models.Q(plan_version__gte=1), name="plan_version_positive"),
        ]


class ScenarioSnapshot(models.Model):
    plan = models.ForeignKey(PurchasePlan, on_delete=models.PROTECT, related_name="scenarios")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    revision = models.PositiveBigIntegerField()
    plan_version = models.PositiveBigIntegerField()
    snapshot = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-revision"]
        constraints = [
            models.UniqueConstraint(fields=["plan", "revision"], name="scenario_plan_revision_unique"),
            models.CheckConstraint(condition=models.Q(revision__gte=1), name="scenario_revision_positive"),
            models.CheckConstraint(condition=models.Q(plan_version__gte=1), name="scenario_plan_version_positive"),
        ]
