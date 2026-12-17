from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, serializers
from rest_framework.authentication import SessionAuthentication
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import JSONParser
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import exception_handler

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP

from .models import AlertActionKind, AlertActionLog, AlertEvent
from .serializers import (
    MAX_ID, ActionLogSerializer, AlertDetailSerializer, AlertFilters, AlertHistorySerializer, AlertSerializer,
    AlertAssigneeFilters, AlertAssigneeSerializer, AssignmentRequest, TransitionRequest,
)
from .workflow import AlertActionError, apply_locked_action, eligible_assignees


class AlertAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated or not user.is_active:
            return False
        roles = set(user.groups.filter(name__in=(ADMIN_GROUP, ANALYST_GROUP)).values_list("name", flat=True))
        view.is_admin = user.is_superuser or ADMIN_GROUP in roles
        return view.is_admin or ANALYST_GROUP in roles


class AlertAdminAccess(AlertAccess):
    def has_permission(self, request, view):
        return super().has_permission(request, view) and view.is_admin


class AlertPagination(PageNumberPagination):
    page_size = 25


def alert_exception_handler(exc, context):
    if isinstance(exc, AlertActionError):
        return Response({"code": exc.code, "detail": str(exc), "fields": exc.fields}, status=exc.status)
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, serializers.ValidationError):
        response.data = {"code": "validation_error", "detail": "Check the submitted fields.", "fields": response.data}
    else:
        detail = response.data["detail"]
        response.data = {"code": detail.code, "detail": str(detail), "fields": {}}
    return response


class AlertAPIView(generics.GenericAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [AlertAccess]
    parser_classes = [JSONParser]
    renderer_classes = [JSONRenderer]
    pagination_class = AlertPagination

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        if "pk" in kwargs and not 0 < kwargs["pk"] <= MAX_ID:
            raise Http404

    def visible_alerts(self):
        alerts = AlertEvent.objects.all()
        if self.is_admin:
            return alerts
        user_id = self.request.user.pk
        return alerts.filter(
            Q(scenario__isnull=True) | Q(scenario__plan__owner_id=user_id) | Q(assignment__assignee_id=user_id)
        )

    def get_alert(self):
        return get_object_or_404(
            self.visible_alerts().select_related("rule", "scenario", "assignment__assignee"), pk=self.kwargs["pk"],
        )

    def get_exception_handler(self):
        return alert_exception_handler


class AlertList(generics.ListAPIView, AlertAPIView):
    serializer_class = AlertSerializer

    def get_queryset(self):
        filters = AlertFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        criteria = dict(filters.validated_data)
        if "assignee" in criteria:
            criteria["assignment__assignee_id"] = criteria.pop("assignee")
        return self.visible_alerts().filter(**criteria).select_related("rule", "scenario", "assignment__assignee")


class AlertHistoryList(generics.ListAPIView, AlertAPIView):
    serializer_class = AlertHistorySerializer

    def get_queryset(self):
        visible_alerts = self.visible_alerts()
        return (
            AlertActionLog.objects.filter(alert__in=visible_alerts)
            .select_related("alert", "actor", "from_assignee", "to_assignee")
            .order_by("-created_at", "-pk")
        )


class AlertAssigneeList(generics.ListAPIView, AlertAPIView):
    permission_classes = [AlertAdminAccess]
    serializer_class = AlertAssigneeSerializer

    def get_queryset(self):
        filters = AlertAssigneeFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        users = eligible_assignees()
        username_field = users.model.USERNAME_FIELD
        if query := filters.validated_data.get("q"):
            users = users.filter(**{f"{username_field}__icontains": query})
        return users.order_by(username_field, "pk")


class AlertDetail(AlertAPIView):
    serializer_class = AlertDetailSerializer

    def get(self, request, pk):
        return Response(self.get_serializer(self.get_alert()).data)


class AlertActionView(AlertAPIView):
    request_serializer = None
    action_kind = None

    @transaction.atomic
    def post(self, request, pk):
        # Check visibility before acquiring the lock, then reload the visible row after any wait.
        get_object_or_404(self.visible_alerts().only("pk"), pk=pk)
        get_object_or_404(AlertEvent.objects.select_for_update().only("pk"), pk=pk)
        alert = self.get_alert()
        serializer = self.request_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action, created = apply_locked_action(
            alert=alert, actor=request.user, is_admin=self.is_admin, kind=self.action_kind, **serializer.validated_data,
        )
        return Response({
            "alert_id": pk,
            "status": action.to_status,
            "version": action.alert_version,
            "assignee_id": action.to_assignee_id,
            "action": ActionLogSerializer(action).data,
        }, status=201 if created else 200)


class AlertActions(generics.ListAPIView, AlertActionView):
    serializer_class = ActionLogSerializer
    request_serializer = TransitionRequest
    action_kind = AlertActionKind.TRANSITION

    def get_queryset(self):
        return self.get_alert().action_logs.select_related("actor", "from_assignee", "to_assignee")


class AlertAssignmentView(AlertActionView):
    request_serializer = AssignmentRequest
    action_kind = AlertActionKind.ASSIGNMENT
