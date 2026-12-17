from django.urls import path

from crm_integration.views import PlanOrganizationLink

from .views import PurchasePlanDetail, PurchasePlanList, ScenarioDetail, ScenarioList


urlpatterns = [
    path("", PurchasePlanList.as_view(), name="purchase-plan-list"),
    path("<int:pk>/", PurchasePlanDetail.as_view(), name="purchase-plan-detail"),
    path("<int:pk>/scenarios/", ScenarioList.as_view(), name="scenario-list"),
    path("<int:pk>/scenarios/<int:snapshot_id>/", ScenarioDetail.as_view(), name="scenario-detail"),
    path("<int:pk>/organization/", PlanOrganizationLink.as_view(), name="plan-organization-link"),
]
