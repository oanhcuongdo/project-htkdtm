from django.db.models.functions import TruncDate
from rest_framework import generics, permissions, serializers
from rest_framework.authentication import SessionAuthentication
from rest_framework.pagination import PageNumberPagination
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import exception_handler

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from cafeflow.data_freshness import VIETNAM_TIME_ZONE

from .models import CollectionRun, QualityIssue, RawDocument


# Only controlled diagnostic text may cross the API boundary. Collectors can store
# credentials, response fragments or arbitrary parser text in their debug fields.
ERROR_TYPES = frozenset({
    "ValueError", "RuntimeError", "HTTPError", "ConnectionError", "Timeout", "ConnectTimeout",
    "ReadTimeout", "SSLError", "ParseError", "PDFSyntaxError", "IntegrityError", "OperationalError",
})

REVIEWABLE_REASONS = frozenset({
    "Day is outside the reported month or in the future",
    "Expected five prices in US cents/lb",
    "Price must be positive",
    "Duplicate date in the ICO PDF",
    "Missing Vietnam domestic average price",
    "Unrecognized futures exchange table",
    "Invalid futures contract month",
    "Missing futures settlement/last price",
    "Invalid regional price date",
    "Missing or invalid currency code/name",
    "RSS item has no title",
    "RSS item has a missing or non-Giacaphe article URL",
    "RSS item URL exceeds the storage limit",
    "Duplicate article URL in the RSS feed",
})


class CollectionRunAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated or not user.is_active:
            return False
        roles = set(user.groups.filter(name__in=(ADMIN_GROUP, ANALYST_GROUP)).values_list("name", flat=True))
        view.include_diagnostics = user.is_superuser or ADMIN_GROUP in roles
        return view.include_diagnostics or ANALYST_GROUP in roles


class CollectionRunFilters(serializers.Serializer):
    source = serializers.SlugField(required=False, max_length=50)
    status = serializers.ChoiceField(choices=CollectionRun.Status.values, required=False)
    started_from = serializers.DateField(required=False)
    started_to = serializers.DateField(required=False)

    def validate(self, attrs):
        start = attrs.get("started_from")
        end = attrs.get("started_to")
        if start and end and start > end:
            raise serializers.ValidationError({"started_to": "End date must be on or after the start date."})
        return attrs


class CollectionRunSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="source.code", read_only=True)
    source_name = serializers.CharField(source="source.name", read_only=True)

    class Meta:
        model = CollectionRun
        fields = (
            "id", "source", "source_name", "status", "http_status", "started_at", "collected_at", "finished_at",
            "rows_received", "created_count", "revised_count", "unchanged_count", "rejected_count",
        )


class RawDocumentMetadataSerializer(serializers.ModelSerializer):
    class Meta:
        model = RawDocument
        fields = ("id", "content_hash", "first_collected_at")


class QualityIssueSerializer(serializers.ModelSerializer):
    reason = serializers.SerializerMethodField()

    class Meta:
        model = QualityIssue
        fields = ("id", "reason")

    def get_reason(self, issue):
        return issue.reason if issue.reason in REVIEWABLE_REASONS else "See collector logs for details."


class CollectionRunPagination(PageNumberPagination):
    page_size = 25


class QualityIssuePagination(CollectionRunPagination):
    page_query_param = "issues_page"


def collection_run_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, serializers.ValidationError):
        response.data = {"code": "validation_error", "detail": "Check the query filters.", "fields": response.data}
    else:
        detail = response.data["detail"]
        response.data = {"code": detail.code, "detail": str(detail), "fields": {}}
    return response


class CollectionRunAPIView(generics.GenericAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [CollectionRunAccess]
    renderer_classes = [JSONRenderer]
    serializer_class = CollectionRunSerializer
    pagination_class = CollectionRunPagination

    def get_queryset(self):
        return CollectionRun.objects.select_related("source").defer("source_url")

    def get_exception_handler(self):
        return collection_run_exception_handler


class CollectionRunList(generics.ListAPIView, CollectionRunAPIView):
    def get_queryset(self):
        filters = CollectionRunFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        runs = super().get_queryset().defer("error")
        if source := values.get("source"):
            runs = runs.filter(source__code=source)
        if status := values.get("status"):
            runs = runs.filter(status=status)
        if "started_from" in values or "started_to" in values:
            runs = runs.alias(started_date=TruncDate("started_at", tzinfo=VIETNAM_TIME_ZONE))
            if "started_from" in values:
                runs = runs.filter(started_date__gte=values["started_from"])
            if "started_to" in values:
                runs = runs.filter(started_date__lte=values["started_to"])
        return runs.order_by("-started_at", "-pk")


class CollectionRunDetail(generics.RetrieveAPIView, CollectionRunAPIView):
    def get_queryset(self):
        runs = super().get_queryset()
        if self.include_diagnostics:
            return runs.select_related("raw_document").defer("raw_document__payload", "raw_document__source_url")
        return runs.defer("error")

    def retrieve(self, request, *args, **kwargs):
        run = self.get_object()
        data = self.get_serializer(run).data
        if self.include_diagnostics:
            issues = run.issues.only("id", "reason").order_by("pk")
            paginator = QualityIssuePagination()
            page = paginator.paginate_queryset(issues, request, view=self)
            error_type, _, _ = run.error.strip().partition(":")
            data["diagnostics"] = {
                "error_type": (error_type if error_type in ERROR_TYPES else "unclassified") if error_type else None,
                "raw_document": RawDocumentMetadataSerializer(run.raw_document).data if run.raw_document else None,
                "quality_issues": paginator.get_paginated_response(QualityIssueSerializer(page, many=True).data).data,
            }
        return Response(data)
