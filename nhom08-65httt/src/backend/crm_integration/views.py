from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers, status
from rest_framework.authentication import SessionAuthentication
from rest_framework.parsers import JSONParser
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from procurement.models import PurchasePlan
from procurement.serializers import StrictFieldsMixin
from procurement.services import PlanVersionConflict, require_plan_version

from .client import CiviCRMError, get_organization, integration_enabled, search_organizations
from .models import store_organization


class CiviCRMAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated or not user.is_active:
            return False
        roles = set(user.groups.filter(name__in=(ADMIN_GROUP, ANALYST_GROUP)).values_list("name", flat=True))
        view.can_access_all = user.is_superuser or ADMIN_GROUP in roles
        return view.can_access_all or ANALYST_GROUP in roles


class CiviCRMAPIView(generics.GenericAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [CiviCRMAccess]
    parser_classes = [JSONParser]
    renderer_classes = [JSONRenderer]

    def crm_error(self, error):
        unavailable = error.unavailable or error.code in {
            "civicrm_unreachable", "civicrm_bad_response", "civicrm_access_denied",
        }
        code = "civicrm_unavailable" if unavailable else error.code
        detail = "CiviCRM hiện không khả dụng. Thử lại sau hoặc liên hệ quản trị viên."
        return Response({"code": code, "detail": detail, "fields": {}},
                        status=status.HTTP_503_SERVICE_UNAVAILABLE if unavailable else status.HTTP_502_BAD_GATEWAY)


class OrganizationSearchQuery(serializers.Serializer):
    q = serializers.CharField(min_length=2, max_length=100, trim_whitespace=True)
    page = serializers.IntegerField(required=False, min_value=1, max_value=5, default=1)

    def validate_q(self, value):
        if any(character in value for character in ("%", "_", "\\")):
            raise serializers.ValidationError("Không dùng ký tự đại diện trong nội dung tìm kiếm.")
        return value


class OrganizationSearch(CiviCRMAPIView):
    def get(self, request):
        filters = OrganizationSearchQuery(data=request.query_params)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        limit = 20
        try:
            results = search_organizations(
                values["q"], limit=limit, offset=(values["page"] - 1) * limit,
            )
        except CiviCRMError as error:
            return self.crm_error(error)
        return Response({
            "results": results,
            "page": values["page"],
            "page_size": limit,
            "has_more": len(results) == limit,
        })


class OrganizationLinkRequest(StrictFieldsMixin, serializers.Serializer):
    expected_plan_version = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    civicrm_contact_id = serializers.IntegerField(min_value=1, max_value=2**63 - 1, allow_null=True)


class PlanOrganizationLink(CiviCRMAPIView):
    def plans(self):
        queryset = PurchasePlan.objects.all()
        if not self.can_access_all:
            queryset = queryset.filter(owner=self.request.user)
        return queryset

    def get(self, request, pk):
        plan = get_object_or_404(self.plans().select_related("civicrm_organization"), pk=pk)
        organization = plan.civicrm_organization
        return Response({
            "plan_id": plan.pk,
            "plan_version": plan.plan_version,
            "organization": self.serialize_organization(organization),
        })

    @staticmethod
    def serialize_organization(organization):
        if organization is None:
            return None
        return {
            "civicrm_contact_id": organization.civicrm_contact_id,
            "display_name": organization.display_name,
            "is_active": organization.is_active,
            "last_synced_at": organization.last_synced_at,
            "url": organization.civicrm_url,
        }

    def post(self, request, pk):
        data = OrganizationLinkRequest(data=request.data)
        data.is_valid(raise_exception=True)
        visible_plan = get_object_or_404(self.plans(), pk=pk)
        try:
            require_plan_version(visible_plan, data.validated_data["expected_plan_version"])
        except PlanVersionConflict:
            return self.version_conflict()
        contact_id = data.validated_data["civicrm_contact_id"]
        contact = None
        if contact_id is not None:
            if not integration_enabled():
                return Response({
                    "code": "civicrm_unavailable",
                    "detail": "CiviCRM chưa được cấu hình.",
                    "fields": {},
                }, status=status.HTTP_503_SERVICE_UNAVAILABLE)
            try:
                contact = get_organization(contact_id)
            except CiviCRMError as error:
                return self.crm_error(error)

        with transaction.atomic():
            plan = get_object_or_404(self.plans().select_for_update(), pk=pk)
            try:
                require_plan_version(plan, data.validated_data["expected_plan_version"])
            except PlanVersionConflict:
                return self.version_conflict()

            organization = store_organization(contact) if contact is not None else None
            plan.civicrm_organization = organization
            plan.plan_version += 1
            plan.save(update_fields=["civicrm_organization", "plan_version", "updated_at"])
        return Response({
            "plan_id": plan.pk,
            "plan_version": plan.plan_version,
            "organization": self.serialize_organization(organization),
        })

    @staticmethod
    def version_conflict():
        return Response({
            "code": "plan_version_conflict",
            "detail": "Kế hoạch đã thay đổi. Tải lại kế hoạch trước khi thử lại.",
            "fields": {"expected_plan_version": ["Hãy dùng phiên bản kế hoạch hiện tại."]},
        }, status=status.HTTP_409_CONFLICT)
