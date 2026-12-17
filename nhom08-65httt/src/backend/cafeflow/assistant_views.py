"""Development Assistant page using local market data and an in-process mock provider."""

import json
from django.conf import settings
from django.contrib.auth import BACKEND_SESSION_KEY, SESSION_KEY, get_user_model
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.core.exceptions import RequestDataTooBig
from django.http import Http404, HttpResponseForbidden, JsonResponse
from django.middleware.csrf import CsrfViewMiddleware
from django.utils.decorators import decorator_from_middleware
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .assistant_question_groups import QUESTION_GROUPS, get_question_group
from .assistant_question_router import route_question
from .assistant_data_service import (
    AssistantAccessDenied,
    AssistantDataServiceError,
    AssistantInputError,
    fetch_assistant_data,
)
from .assistant_response_service import orchestrate_assistant_response
from .llm_service import LLMConfig, LLMMessage, LLMService
from .news_read import can_read_news

_CONNECTED_GROUP_IDS = {"coffee_prices", "exchange_rates", "market_movements", "market_news", "data_freshness"}


class _AssistantCSRFMiddleware(CsrfViewMiddleware):
    def _reject(self, request, reason):
        return _api_error("csrf_failed", "CSRF verification failed.", 403)


def _api_error(code, detail, status, fields=None):
    return JsonResponse({"code": code, "detail": detail, "fields": fields or {}}, status=status)


class _DuplicateJSONKeyError(ValueError):
    def __init__(self, key):
        self.key = key
        super().__init__("duplicate_json_key")


def _json_object_without_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateJSONKeyError(key)
        result[key] = value
    return result


def assistant_enabled():
    return settings.CAFEFLOW_ASSISTANT_ENABLED


def assistant_context(request):
    return {"assistant_enabled": assistant_enabled() and can_read_news(request.user)}


def _api_answer(status, answer, *, as_of, data_status="not_requested",
                answer_mode="none", reason_code=None, records=()):
    warnings = sorted({row.freshness_status for row in records
                       if row.freshness_status in ("stale", "threshold_unconfigured")})
    if any(dict(row.attributes).get("fixture_only") == "true" for row in records):
        warnings.append("fixture_only")
    if any(dict(row.attributes).get("movement_status") == "previous_observation_missing" for row in records):
        warnings.append("previous_observation_missing")
    evidence = [
        {"label": row.label, "value": row.value, "unit": row.unit, "source": row.source,
         "source_url": row.source_url, "observed_at": row.observed_at, "retrieved_at": row.retrieved_at,
         "is_stale": row.is_stale, "freshness_status": row.freshness_status, "record_id": row.record_id,
         "attributes": dict(row.attributes)}
        for row in records
    ]
    return JsonResponse({
        "status": status, "data_status": data_status, "answer_mode": answer_mode,
        "reason_code": reason_code, "warnings": warnings, "as_of": as_of,
        "answer": answer, "evidence": evidence,
    })


def _answer_mode(response_result):
    if response_result.llm_status == "used":
        return "mock_ordered"
    if response_result.llm_status.startswith("fallback_"):
        return "fallback"
    return "backend"


def _session_belongs_to_inactive_user(request):
    """Distinguish an inactive account's stale session from an anonymous session."""
    user_id = request.session.get(SESSION_KEY)
    backend_path = request.session.get(BACKEND_SESSION_KEY)
    if not user_id or backend_path not in settings.AUTHENTICATION_BACKENDS:
        return False
    try:
        user = get_user_model()._default_manager.only("is_active").filter(pk=user_id).first()
    except (TypeError, ValueError):
        return False
    return user is not None and not user.is_active


@never_cache
@csrf_exempt
def assistant_query_api(request):
    """Strict, session-authenticated, read-only JSON API for Assistant queries."""
    if request.method != "POST":
        response = _api_error("method_not_allowed", "Only POST is supported.", 405)
        response["Allow"] = "POST"
        return response
    if not assistant_enabled():
        return _api_error("assistant_disabled", "Assistant is disabled.", 404)
    return _enabled_query_api(request)


@decorator_from_middleware(_AssistantCSRFMiddleware)
def _enabled_query_api(request):
    if not request.user.is_authenticated:
        if _session_belongs_to_inactive_user(request):
            return _api_error(
                "permission_denied", "You do not have permission to use the Assistant.", 403,
            )
        return _api_error("not_authenticated", "Authentication is required.", 403)
    if not can_read_news(request.user):
        return _api_error("permission_denied", "You do not have permission to use the Assistant.", 403)

    media_type = request.content_type or ""
    if media_type.lower() != "application/json":
        return _api_error("unsupported_media_type", "Content-Type must be application/json.", 415)
    try:
        body = request.body
        if len(body) > 16_384:
            return _api_error("invalid_request", "Request body is too large.", 400)
        payload = json.loads(
            body.decode("utf-8"), object_pairs_hook=_json_object_without_duplicate_keys,
        )
    except _DuplicateJSONKeyError as exc:
        return _api_error(
            "invalid_request", "Request contains a duplicate field.", 400,
            {exc.key: "Duplicate field."},
        )
    except (ValueError, RecursionError, RequestDataTooBig):
        return _api_error("invalid_request", "Request body must be valid JSON.", 400)
    if not isinstance(payload, dict):
        return _api_error("invalid_request", "Request body must be a JSON object.", 400)
    fields = {}
    if set(payload) != {"question"}:
        unexpected = sorted(set(payload) - {"question"})
        missing = "question" not in payload
        if missing:
            fields["question"] = "This field is required."
        for key in unexpected:
            fields[key] = "Unknown field."
        return _api_error("invalid_request", "Request fields are invalid.", 400, fields)
    question = payload["question"]
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        fields["question"] = "Must contain 1 to 500 characters."
        return _api_error("invalid_request", "Question is invalid.", 400, fields)

    reference = timezone.now()
    try:
        routing_result = route_question(question)
        status = routing_result.status
        if status in ("empty", "invalid_input", "ambiguous"):
            return _api_answer("needs_clarification", routing_result.answer, as_of=reference,
                               reason_code="ambiguous_question")
        if status == "unsupported":
            return _api_answer("unsupported", routing_result.answer, as_of=reference,
                               reason_code="unsupported_question")
        data_result = fetch_assistant_data(request.user, routing_result.group_id, question, as_of=reference)
        if data_result.availability == "needs_clarification":
            return _api_answer("needs_clarification", "Please specify a supported source, series, rate type or period.",
                               as_of=reference, reason_code=data_result.reason_code)
        response_result = orchestrate_assistant_response(
            request.user, question, routing_result, data_result,
            llm_service=get_assistant_llm_service(), approved_for_local_mock=True,
        )
        if response_result.status == "answered":
            summary, answer_lines = compose_data_answer(routing_result.group_id, response_result.records)
            answer = "\n".join((summary, *answer_lines))
            mode = _answer_mode(response_result)
            return _api_answer("answered", answer, as_of=reference,
                               data_status="fixture" if routing_result.group_id == "market_news" else "available",
                               answer_mode=mode, records=response_result.records,
                               reason_code=response_result.llm_status if mode == "fallback" else None)
        return _api_answer("unavailable", "No usable data is available for this question.",
                           as_of=reference, data_status="unavailable" if data_result.availability == "available"
                           else data_result.availability,
                           reason_code=data_result.reason_code or "invalid_evidence")
    except AssistantAccessDenied:
        return _api_error("permission_denied", "You do not have permission to read this data.", 403)
    except AssistantInputError:
        return _api_answer("needs_clarification", "Please clarify your question.", as_of=reference,
                           reason_code="invalid_selection")
    except AssistantDataServiceError:
        return _api_error("retrieval_unavailable", "Requested data is temporarily unavailable.", 503)
    except Exception:
        return _api_error("retrieval_unavailable", "Assistant is temporarily unavailable.", 503)


class _AssistantLocalMockTransport:
    provider = "mock"

    def complete(self, config, messages: tuple[LLMMessage, ...]) -> str:
        """Return local record aliases in order; this transport performs no I/O."""
        payload = json.loads(messages[-1].content)
        record_ids = [record["order_key"] for record in payload["records"]]
        return json.dumps({"schema_version": "assistant-record-order-v1", "record_order": record_ids})


def _local_mock_service() -> LLMService:
    return LLMService(
        LLMConfig(provider="mock", model="cafeflow-local-mock", api_key="local-mock-only",
                  timeout_seconds=1, max_retries=0),
        _AssistantLocalMockTransport(),
    )


def _timestamp_text(value):
    return value.isoformat() if value is not None else "chưa ghi nhận"


def _stale_warning(record):
    if record.is_stale:
        return " Cảnh báo: dữ liệu đã cũ, không đại diện cho dữ liệu hiện tại."
    return ""


def _record_answer_line(group_id, record):
    attributes = dict(record.attributes)
    if group_id == "coffee_prices":
        series = attributes.get("series", record.label)
        value = "chưa có giá trị" if record.value is None else record.value
        unit = f" {record.unit}" if record.unit else ""
        return (
            f"{series}: {value}{unit}; nguồn {record.source}; "
            f"hiệu lực {_timestamp_text(record.observed_at)}; "
            f"thu thập {_timestamp_text(record.retrieved_at)}."
            f"{_stale_warning(record)}"
        )
    if group_id == "exchange_rates":
        currency = attributes.get("currency_code", "currency chưa ghi nhận")
        rate_type = attributes.get("rate_type", "rate type chưa ghi nhận")
        value = "chưa có tỷ giá" if record.value is None else record.value
        unit = f" {record.unit}" if record.unit else ""
        return (
            f"{currency} · {rate_type}: {value}{unit}; nguồn {record.source}; "
            f"hiệu lực {_timestamp_text(record.observed_at)}; "
            f"thu thập {_timestamp_text(record.retrieved_at)}."
        )

    if group_id == "market_movements":
        value = "chưa có giá trị" if record.value is None else record.value
        unit = f" {record.unit}" if record.unit else ""
        if "change_percent" in attributes:
            return (
                f"{attributes.get('series', record.label)}: {value}{unit}; biến động "
                f"{attributes['change_value']} {record.unit} ({attributes['change_percent']}%); "
                f"nguồn {record.source}; hiệu lực {_timestamp_text(record.observed_at)}; "
                f"record ID {record.record_id}."
                f"{_stale_warning(record)}"
            )
        if attributes.get("movement_status") == "previous_observation":
            return (
                f"Quan sát trước {attributes.get('series', record.label)}: {value}{unit}; "
                f"hiệu lực {_timestamp_text(record.observed_at)}; record ID {record.record_id}."
                f"{_stale_warning(record)}"
            )
        return (
            f"{attributes.get('series', record.label)}: {value}{unit}; thiếu quan sát trước nên "
            f"không tính phần trăm; nguồn {record.source}; record ID {record.record_id}."
            f"{_stale_warning(record)}"
        )

    if group_id == "market_news":
        return f"{record.value} Fixture tổng hợp, không phải tin đã thu thập."

    source_code = attributes.get("source_code", record.source)
    if record.label == "Lần thu thập gần nhất":
        return (
            f"{source_code}: trạng thái thu thập {record.value or 'chưa ghi nhận'}; "
            f"bắt đầu {attributes.get('started_at') or 'chưa ghi nhận'}; "
            f"kết thúc {attributes.get('finished_at') or 'chưa ghi nhận'}; "
            f"thu thập lúc {_timestamp_text(record.retrieved_at)}."
        )
    stale = "chưa xác định" if record.is_stale is None else ("cũ" if record.is_stale else "trong ngưỡng")
    return (
        f"{source_code} · {record.label}: hiệu lực {_timestamp_text(record.observed_at)}; "
        f"thu thập {_timestamp_text(record.retrieved_at)}; "
        f"freshness {record.freshness_status or 'chưa xác định'}; is_stale {stale}."
    )


def compose_data_answer(group_id, records):
    """Create a deterministic UI answer from data service records, without synthesis."""
    answer_lines = tuple(_record_answer_line(group_id, record) for record in records)
    if group_id == "coffee_prices":
        summary = (
            f"Tìm thấy {len(records)} quan sát giá hợp lệ. "
            "Không thay bằng chuỗi khác nếu thiếu dữ liệu mặc định."
        )
    elif group_id == "exchange_rates":
        summary = (
            f"Tìm thấy {len(records)} observation tỷ giá hợp lệ. "
            "Mỗi currency và rate type được giữ riêng."
        )
    elif group_id == "market_movements":
        summary = "Biến động được tính từ hai quan sát hợp lệ cùng series, source và unit."
        if records and dict(records[0].attributes).get("movement_status") == "previous_observation_missing":
            summary += " Thiếu quan sát trước nên không có phần trăm."
    elif group_id == "market_news":
        summary = "Chỉ dùng fixture tổng hợp; không đọc tin thật và không ghép tin với giá."
    else:
        summary = f"Có {len(records)} bản ghi trạng thái và observation."
        if all(
            record.freshness_status == "threshold_unconfigured" and record.is_stale is None
            for record in records
        ):
            summary += " Threshold chưa cấu hình; không thể kết luận dữ liệu mới hay cũ."
        else:
            summary += " Trạng thái freshness được hiển thị riêng theo từng bản ghi backend."
    return summary, answer_lines


def get_assistant_llm_service():
    """Return a mock service that has no provider credentials or network transport."""
    return _local_mock_service()


@never_cache
@require_http_methods(["GET", "POST"])
def assistant_page(request):
    if not assistant_enabled():
        raise Http404
    return _enabled_page(request)


@login_required(login_url="news-login")
def _enabled_page(request):
    if not can_read_news(request.user):
        return HttpResponseForbidden("You do not have permission to use the Assistant.")

    question = ""
    routing_result = None
    status = None
    group = None
    answer = ""
    assistant_records = ()
    answer_lines = ()
    assistant_answer_mode = "backend"

    if request.method == "POST":
        question = request.POST.get("question", "")
        try:
            routing_result = route_question(question if len(question) <= 500 else None)
            status = routing_result.status
            answer = routing_result.answer
            if status == "routed":
                group = get_question_group(routing_result.group_id)
                try:
                    data_result = fetch_assistant_data(
                        request.user, routing_result.group_id, question, as_of=timezone.now(),
                    )
                except AssistantAccessDenied:
                    return HttpResponseForbidden("You do not have permission to read this data.")
                except AssistantInputError:
                    status = "needs_clarification"
                    answer = "Please ask one clear question within the supported market topics."
                except AssistantDataServiceError:
                    status = "unavailable"
                    answer = "The requested market data is temporarily unavailable. Please try again later."
                else:
                    try:
                        response_result = orchestrate_assistant_response(
                            request.user,
                            question,
                            routing_result,
                            data_result,
                            llm_service=get_assistant_llm_service(),
                            approved_for_local_mock=True,
                        )
                    except AssistantAccessDenied:
                        return HttpResponseForbidden("You do not have permission to read this data.")
                    assistant_records = response_result.records
                    if response_result.status == "answered":
                        status = ("needs_clarification" if data_result.availability == "needs_clarification"
                                  else response_result.status)
                        if response_result.llm_status == "used":
                            assistant_answer_mode = "mock_ordered"
                        answer, answer_lines = compose_data_answer(
                            routing_result.group_id, assistant_records,
                        )
                    else:
                        status = response_result.status
                        answer = {
                            "news_source_rights_unconfirmed":
                                "Market news is unavailable until the source usage rights are confirmed.",
                            "movement_comparison_policy_unconfirmed":
                                "Market movement comparison is unavailable until its comparison policy is confirmed.",
                            "no_valid_observations":
                                "No valid observations are available for this question.",
                        }.get(data_result.reason_code, "Please specify a supported source, series, rate type or period."
                              if status == "needs_clarification" else "The requested market data is unavailable.")
            elif status == "ambiguous":
                status = "needs_clarification"
            elif status in ("empty", "invalid_input"):
                status = "needs_clarification"
        except Exception:
            # Do not expose internal details to the page.
            status = "unavailable"
            answer = "The Assistant is temporarily unavailable. Please try again."

    status_labels = {
        "answered": "Đã truy xuất dữ liệu",
        "unsupported": "Ngoài phạm vi hỗ trợ",
        "needs_clarification": "Cần làm rõ câu hỏi",
        "unavailable": "Tạm thời không khả dụng",
    }
    return render(request, "cafeflow/assistant.html", {
        "question": question,
        "question_groups": QUESTION_GROUPS,
        "connected_question_groups": tuple(
            item for item in QUESTION_GROUPS if item.id in _CONNECTED_GROUP_IDS
        ),
        "unavailable_question_groups": tuple(
            item for item in QUESTION_GROUPS if item.id not in _CONNECTED_GROUP_IDS
        ),
        "routing_result": routing_result,
        "assistant_status": status,
        "status_label": status_labels.get(status, ""),
        "routed_group": group,
        "answer": answer,
        "assistant_records": assistant_records,
        "answer_lines": answer_lines,
        "assistant_answer_mode": assistant_answer_mode,
    })
