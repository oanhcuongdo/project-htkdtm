from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics, mixins, permissions, serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import APIException
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import JSONParser
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import exception_handler

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from cafeflow.price_conversion import PriceConversionError
from cafeflow.procurement_cost import ProcurementCostError
from cafeflow.procurement_inputs import ProcurementInputError

from .models import PurchasePlan, ScenarioSnapshot
from .serializers import (
    MAX_ID, PlanPatchSerializer, PlanVersionSerializer, PurchasePlanSerializer,
    ScenarioCreateSerializer, ScenarioSnapshotSerializer,
)
from .services import PlanVersionConflict, create_scenario, require_plan_version


class ProcurementPagination(PageNumberPagination):
    page_size = 25


def error_response(code, detail, http_status, fields=None):
    return Response({"code": code, "detail": detail, "fields": fields or {}}, status=http_status)


class ProcurementAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated or not user.is_active:
            return False
        roles = set(user.groups.filter(name__in=(ADMIN_GROUP, ANALYST_GROUP)).values_list("name", flat=True))
        view.can_access_all = user.is_superuser or ADMIN_GROUP in roles
        return view.can_access_all or ANALYST_GROUP in roles


class ProcurementView(generics.GenericAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [ProcurementAccess]
    parser_classes = [JSONParser]
    renderer_classes = [JSONRenderer]
    pagination_class = ProcurementPagination

    def plans(self):
        queryset = PurchasePlan.objects.all()
        if self.can_access_all:
            return queryset
        return queryset.filter(owner_id=self.request.user.pk)

    def get_plan(self, *, lock=False):
        queryset = self.plans()
        if lock:
            queryset = queryset.select_for_update()
        return get_object_or_404(queryset, pk=self.kwargs["pk"])

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if any(not 0 < value <= MAX_ID for value in self.kwargs.values()):
            raise Http404

    def get_exception_handler(self):
        return self.format_error

    @staticmethod
    def format_error(exc, context):
        if isinstance(exc, PlanVersionConflict):
            detail = "Plan has changed. Reload the plan and retry with its current version."
            return error_response("plan_version_conflict", detail, 409, {"expected_plan_version": [detail]})
        if isinstance(exc, ProtectedError):
            return error_response("plan_has_scenarios", "A plan with saved snapshots cannot be deleted.", 409)
        if isinstance(exc, (ProcurementInputError, ProcurementCostError, PriceConversionError)):
            field = getattr(exc, "field", None)
            missing = exc.code in {"price_not_found", "fx_not_found"}
            fields = {field: [str(exc)]} if field else None
            return error_response(exc.code, str(exc), 404 if missing else 400, fields)

        response = exception_handler(exc, context)
        if response is None:
            return None
        if isinstance(exc, serializers.ValidationError):
            response.data = {"code": "validation_error", "detail": "Check the submitted fields.", "fields": response.data}
        else:
            detail = response.data["detail"]
            code = getattr(detail, "code", exc.default_code if isinstance(exc, APIException) else "not_found")
            response.data = {"code": code, "detail": str(detail), "fields": {}}
        return response


class PurchasePlanList(mixins.ListModelMixin, mixins.CreateModelMixin, ProcurementView):
    serializer_class = PurchasePlanSerializer

    def get_queryset(self):
        return self.plans()

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)

    def get(self, request):
        return self.list(request)

    def post(self, request):
        return self.create(request)


class PurchasePlanDetail(ProcurementView):
    serializer_class = PurchasePlanSerializer

    def get(self, request, pk):
        return Response(self.get_serializer(self.get_plan()).data)

    @transaction.atomic
    def patch(self, request, pk):
        plan = self.get_plan(lock=True)
        serializer = PlanPatchSerializer(plan, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        if "expected_plan_version" not in values or len(values) < 2:
            raise serializers.ValidationError({
                "expected_plan_version": ["Supply the current version and at least one plan field."],
            })
        require_plan_version(plan, values.pop("expected_plan_version"))
        serializer.save(plan_version=plan.plan_version + 1)
        return Response(self.get_serializer(plan).data)

    @transaction.atomic
    def delete(self, request, pk):
        plan = self.get_plan(lock=True)
        version = PlanVersionSerializer(data=request.query_params)
        version.is_valid(raise_exception=True)
        require_plan_version(plan, version.validated_data["expected_plan_version"])
        plan.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ScenarioList(mixins.ListModelMixin, ProcurementView):
    serializer_class = ScenarioSnapshotSerializer

    def get_queryset(self):
        return self.get_plan().scenarios.all()

    def get(self, request, pk):
        return self.list(request)

    def post(self, request, pk):
        serializer = ScenarioCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            scenario = create_scenario(
                plans=self.plans(), plan_id=pk, actor=request.user, **serializer.validated_data,
            )
        except PurchasePlan.DoesNotExist as exc:
            raise Http404 from exc
        return Response(self.get_serializer(scenario).data, status=status.HTTP_201_CREATED)


class ScenarioDetail(ProcurementView):
    serializer_class = ScenarioSnapshotSerializer

    def get(self, request, pk, snapshot_id):
        scenario = get_object_or_404(ScenarioSnapshot, plan=self.get_plan(), pk=snapshot_id)
        return Response(self.get_serializer(scenario).data)
