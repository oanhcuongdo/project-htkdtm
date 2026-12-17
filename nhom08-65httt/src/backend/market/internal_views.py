import hmac
import os
import re
from datetime import date
from datetime import timedelta

from django.conf import settings
from django.db import DatabaseError
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from alerts.collection_workflow import collection_stream, evaluate_collection_alerts
from market import collection, ico
from market.frankfurter import collect_frankfurter
from market.giacaphe_collection import collect_giacaphe
from market.giacaphe_news import FEED_URL, SOURCE_CODE
from market.models import CollectionRun
from market.news_collection import collect_giacaphe_news
from market.news_highlights import build_run_highlights
from market.vcb_collection import DEFAULT_XML_URL, collect_vcb

MONTH_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}$")
GIACAPHE_NEWS_STALE_HOURS = 36


def _error_response(http_status: int, code: str, detail: str, fields: dict | None = None) -> Response:
    payload: dict[str, object] = {"code": code, "detail": detail}
    if fields is not None:
        payload["fields"] = fields
    return Response(payload, status=http_status)


def _internal_token_error(request):
    expected_token = os.environ.get("N8N_INTERNAL_TOKEN", "")
    if not expected_token:
        return _error_response(503, "internal_token_not_configured", "Internal collector is not configured.")
    provided_token = request.headers.get("X-Internal-Token", "")
    if not provided_token or not hmac.compare_digest(provided_token, expected_token):
        return _error_response(403, "forbidden", "Invalid or missing internal collector token.")
    return None


def _format_timestamp(value):
    return timezone.localtime(value).isoformat() if value is not None else None


def _parse_collection_target(data) -> tuple[str, tuple[int, int] | None]:
    if data in (None, {}):
        return ico.CURRENT_URL, None
    if not isinstance(data, dict):
        raise ValueError({"non_field_errors": ["Request body must be a JSON object."]})

    unknown_keys = sorted(key for key in data.keys() if key != "month")
    if unknown_keys:
        raise ValueError({key: ["This field is not allowed."] for key in unknown_keys})

    month_raw = data.get("month")
    if month_raw in (None, ""):
        return ico.CURRENT_URL, None
    if not isinstance(month_raw, str) or not MONTH_PATTERN.fullmatch(month_raw):
        raise ValueError({"month": ["month must be a valid YYYY-MM."]})

    try:
        archive_date = date.fromisoformat(f"{month_raw}-01")
    except ValueError as error:
        raise ValueError({"month": ["month must be a valid YYYY-MM."]}) from error

    expected_month = (archive_date.year, archive_date.month)
    try:
        url = ico.source_url_for_month(archive_date, timezone.localdate())
    except ValueError as error:
        raise ValueError({"month": ["month cannot be in the future."]}) from error
    return url, expected_month


class InternalIcoCollectView(APIView):
    """Machine-to-machine endpoint for n8n to trigger the existing ICO collector."""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        expected_token = os.environ.get("N8N_INTERNAL_TOKEN", "")
        if not expected_token:
            return _error_response(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "internal_token_not_configured",
                "N8N_INTERNAL_TOKEN is not configured.",
            )

        provided_token = request.headers.get("X-Internal-Token", "")
        if not provided_token or not hmac.compare_digest(provided_token, expected_token):
            return _error_response(
                status.HTTP_403_FORBIDDEN,
                "forbidden",
                "Invalid or missing internal collector token.",
            )

        try:
            source_url, expected_month = _parse_collection_target(request.data)
        except ValueError as error:
            return _error_response(
                status.HTTP_400_BAD_REQUEST,
                "invalid_payload",
                "Invalid request payload.",
                fields=error.args[0],
            )

        try:
            run = collection.collect_ico(source_url, expected_month)
        except RuntimeError as error:
            if "already running" in str(error).lower():
                return _error_response(
                    status.HTTP_409_CONFLICT,
                    "collection_locked",
                    "An ICO collection is already running.",
                )
            return _error_response(
                status.HTTP_502_BAD_GATEWAY,
                "collection_failed",
                "ICO collection failed.",
            )
        except Exception:
            return _error_response(
                status.HTTP_502_BAD_GATEWAY,
                "collection_failed",
                "ICO collection failed.",
            )

        return Response(
            {
                "run_id": run.pk,
                "source": run.source.code,
                "status": run.status,
                "http_status": run.http_status,
                "raw_document_id": run.raw_document_id,
                "rows_received": run.rows_received,
                "created_count": run.created_count,
                "revised_count": run.revised_count,
                "unchanged_count": run.unchanged_count,
                "rejected_count": run.rejected_count,
                "started_at": _format_timestamp(run.started_at),
                "finished_at": _format_timestamp(run.finished_at),
            },
            status=status.HTTP_200_OK,
        )


class InternalGiacapheNewsCollectView(APIView):
    """Token-protected n8n trigger for the Giacaphe RSS metadata collector."""

    authentication_classes = []
    permission_classes = []

    def post(self, request):
        expected_token = os.environ.get("N8N_INTERNAL_TOKEN", "")
        if not expected_token:
            return _error_response(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "internal_token_not_configured",
                "Internal collector is not configured.",
            )

        provided_token = request.headers.get("X-Internal-Token", "")
        if not provided_token or not hmac.compare_digest(provided_token, expected_token):
            return _error_response(
                status.HTTP_403_FORBIDDEN,
                "forbidden",
                "Invalid or missing internal collector token.",
            )

        if request.data not in (None, {}):
            return _error_response(
                status.HTTP_400_BAD_REQUEST,
                "invalid_payload",
                "Request body must be an empty JSON object.",
            )

        try:
            run = collect_giacaphe_news()
        except RuntimeError as error:
            if "already running" in str(error).lower():
                return _error_response(
                    status.HTTP_409_CONFLICT,
                    "collection_locked",
                    "A Giacaphe news collection is already running.",
                )
            return _error_response(
                status.HTTP_502_BAD_GATEWAY,
                "collection_failed",
                "Giacaphe news collection failed.",
            )
        except Exception:
            return _error_response(
                status.HTTP_502_BAD_GATEWAY,
                "collection_failed",
                "Giacaphe news collection failed.",
            )

        return Response(
            {
                "run_id": run.pk,
                "source": run.source.code,
                "status": run.status,
                "http_status": run.http_status,
                "rows_received": run.rows_received,
                "created_count": run.created_count,
                "revised_count": run.revised_count,
                "unchanged_count": run.unchanged_count,
                "rejected_count": run.rejected_count,
                "started_at": _format_timestamp(run.started_at),
                "collected_at": _format_timestamp(run.collected_at),
                "finished_at": _format_timestamp(run.finished_at),
            },
            status=status.HTTP_200_OK,
        )


class InternalGiacapheNewsStatusView(APIView):
    """Read-only freshness status for the internal scheduler/operations monitor."""

    authentication_classes = []
    permission_classes = []

    def get(self, request):
        expected_token = os.environ.get("N8N_INTERNAL_TOKEN", "")
        if not expected_token:
            return _error_response(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "internal_token_not_configured",
                "Internal collector is not configured.",
            )
        provided_token = request.headers.get("X-Internal-Token", "")
        if not provided_token or not hmac.compare_digest(provided_token, expected_token):
            return _error_response(
                status.HTTP_403_FORBIDDEN,
                "forbidden",
                "Invalid or missing internal collector token.",
            )

        try:
            runs = CollectionRun.objects.filter(source__code="giacaphe", source_url=FEED_URL)
            latest = runs.order_by("-started_at", "-pk").first()
            last_success = runs.filter(
                status=CollectionRun.Status.SUCCEEDED,
                collected_at__isnull=False,
            ).order_by("-collected_at", "-pk").first()
        except Exception:
            return _error_response(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "collector_status_unavailable",
                "Collector status is temporarily unavailable.",
            )

        now = timezone.now()
        stale_after = timedelta(hours=GIACAPHE_NEWS_STALE_HOURS)
        is_stale = last_success is None or now - last_success.collected_at > stale_after
        return Response(
            {
                "source": "giacaphe",
                "latest_run_status": latest.status if latest else None,
                "last_successful_collection": _format_timestamp(last_success.collected_at) if last_success else None,
                "checked_at": _format_timestamp(now),
                "stale_after_hours": GIACAPHE_NEWS_STALE_HOURS,
                "is_stale": is_stale,
            },
            status=status.HTTP_200_OK,
        )



class InternalLatestCollectionView(APIView):
    authentication_classes = []
    permission_classes = []
    source_name = ""

    def post(self, request):
        denied = _internal_token_error(request)
        if denied is not None:
            return denied
        if request.data not in (None, {}):
            return _error_response(400, "invalid_payload", "Request body must be an empty JSON object.")
        try:
            run = self.collect()
        except RuntimeError as error:
            if "already running" in str(error).lower():
                return _error_response(409, "collection_locked", f"A {self.source_name} collection is already running.")
            return _error_response(502, "collection_failed", f"{self.source_name} collection failed.")
        except Exception:
            return _error_response(502, "collection_failed", f"{self.source_name} collection failed.")
        return Response({
            "run_id": run.pk, "source": run.source.code, "status": run.status, "http_status": run.http_status,
            "raw_document_id": run.raw_document_id, "rows_received": run.rows_received,
            "created_count": run.created_count, "revised_count": run.revised_count,
            "unchanged_count": run.unchanged_count, "rejected_count": run.rejected_count,
            "started_at": _format_timestamp(run.started_at), "collected_at": _format_timestamp(run.collected_at),
            "finished_at": _format_timestamp(run.finished_at),
        })


class InternalVcbCollectView(InternalLatestCollectionView):
    source_name = "Vietcombank"

    def collect(self):
        return collect_vcb(os.environ.get("VCB_XML_URL") or DEFAULT_XML_URL)


class InternalGiacaphePriceCollectView(InternalLatestCollectionView):
    source_name = "Giacaphe price"

    def collect(self):
        return collect_giacaphe()


class InternalFrankfurterCollectView(InternalLatestCollectionView):
    source_name = "Frankfurter FX"

    def collect(self):
        return collect_frankfurter()


class InternalCollectionAlertsView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request, pk):
        denied = _internal_token_error(request)
        if denied is not None:
            return denied
        if request.data not in (None, {}):
            return _error_response(400, "invalid_payload", "Request body must be an empty JSON object.")
        run = CollectionRun.objects.select_related("source").filter(pk=pk).first()
        if run is None:
            return _error_response(404, "run_not_found", "Collection run was not found.")
        stream = collection_stream(run)
        if run.status != CollectionRun.Status.SUCCEEDED or run.finished_at is None or stream is None:
            return _error_response(409, "run_not_eligible", "A successful supported collection run is required.")
        try:
            results = evaluate_collection_alerts(run, stream)
        except ValueError:
            return _error_response(503, "alert_config_invalid", "Scheduled alert configuration is invalid.")
        except DatabaseError:
            return _error_response(503, "alert_storage_unavailable", "Alert storage is temporarily unavailable.")
        failed = any(result["status"] == "error" for result in results)
        return Response({
            "run_id": run.pk,
            "stream": stream,
            "status": "failed" if failed else "evaluated" if results else "skipped",
            "results": results,
        }, status=502 if failed else 200)


class InternalGiacapheNewsHighlightsView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request, pk):
        denied = _internal_token_error(request)
        if denied is not None:
            return denied
        if request.data not in (None, {}):
            return _error_response(400, "invalid_payload", "Request body must be an empty JSON object.")
        run = CollectionRun.objects.select_related("source").filter(pk=pk).first()
        if run is None:
            return _error_response(404, "run_not_found", "Collection run was not found.")
        if (
            run.status != CollectionRun.Status.SUCCEEDED
            or run.finished_at is None
            or run.collected_at is None
            or run.source.code != SOURCE_CODE
            or run.source_url != FEED_URL
        ):
            return _error_response(409, "run_not_eligible", "A successful Giacaphe news collection run is required.")
        if not settings.CAFEFLOW_GIACAPHE_ARTICLE_HIGHLIGHTS_ENABLED:
            return Response({"run_id": run.pk, "status": "disabled"})
        counts = build_run_highlights(run)
        return Response({"run_id": run.pk, "status": "checked", **counts})
