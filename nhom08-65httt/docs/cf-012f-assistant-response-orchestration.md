# CF-012F — Assistant Response Orchestration

> Hồ sơ tại mốc triển khai ban đầu. Với cấu hình, ví dụ và hành vi sau review tích hợp, xem [hợp đồng Assistant v1](cf-012a-assistant-api-contract-proposal.md). Kết quả lịch sử áp dụng cho snapshot nêu trong từng hồ sơ.

**Status:** provider-neutral orchestration implemented for development. No provider/transport is configured, no API key is read, and external processing remains disabled in the Assistant view.

## Flow and permission boundary

1. `assistant_page` authenticates the user and checks the shared Admin/Analyst access rule before invoking the deterministic router.
2. Unsupported or ambiguous router results do not reach the Assistant Data Service or the LLM.
3. For a routed group, `fetch_assistant_data()` checks role and per-group Django view permissions before market queries.
4. `orchestrate_assistant_response()` repeats role and per-group permission checks before considering LLM use. It requires a matching `available` data result containing records and only accepts the three enabled groups: `coffee_prices`, `exchange_rates`, and `data_freshness`.
5. A permitted mock/injected `LLMService` may return a record ordering. The view composes the final answer and data lines again from the original `AssistantDataRecord` values. The model cannot provide answer prose, values, units, evidence, sources, URLs, timestamps, or freshness states.

`market_movements` and `market_news` return `unavailable` and skip the LLM even if a caller supplies an inconsistent `available` result. No news excerpt or analysis is added to prompts.

## Internal prompt and output schema

Prompt version/schema: `assistant-record-order-v1`.

The user message is compact JSON containing only:

- `schema_version`
- `group_id`
- `user_question_untrusted`
- `records`: local aliases (`r1`, `r2`, …), group-specific category metadata, and a fixed record kind for freshness records

Values, units, source names/URLs, timestamps, freshness status, revision identifiers, database identifiers, raw model objects and errors are excluded. Category metadata is restricted to a small group-specific allowlist and a conservative character set. The system instruction treats question and metadata as untrusted data, forbids tool/database use, and asks for exactly this JSON object:

```json
{
  "schema_version": "assistant-record-order-v1",
  "record_order": ["r2", "r1"]
}
```

Validation rejects extra/missing fields, a wrong schema version, unknown IDs, duplicates, omissions, and non-list output. It requires every supplied record ID exactly once. Only then does the backend reorder the original record objects; model output cannot overwrite their content.

## Fallback and technical status

`AssistantResponseResult.llm_status` is an internal diagnostic only; it is not added to the CF-012A API proposal or template response. Values distinguish skipped routing/unavailable, not configured/not approved, successful ordering, and safe fallback causes.

- No injected service or no explicit `approved_for_external_processing=True`: use existing deterministic answer order.
- Timeout, provider error, malformed JSON, invalid schema/ID, or unexpected adapter error: retain original records and use the deterministic answer.
- Unsupported, ambiguous, unavailable, mismatched group, empty records, or any group outside the three enabled groups: do not call the LLM. Unavailable remains unavailable and is never converted to answered.
- Error details and provider payloads are not rendered or logged by this layer.

The view's `get_assistant_llm_service()` currently returns `None`; it does not load environment credentials or instantiate a provider. The view also does not approve external processing. Tests inject `LLMService` with a mock transport and never perform network calls.

## Security boundaries and limitations

- The LLM has no tools, ORM access, or database connection. All market access remains in the permission-checked Data Service.
- The model controls only ordering. Numeric facts and provenance remain deterministic and source-backed in the rendered records.
- Prompt instructions cannot guarantee that a future model ignores prompt injection. The closed output schema and exact ID permutation limit the effect of such input to record ordering.
- No concrete provider adapter exists. Provider/model selection, secret storage, transport timeout enforcement, logging behavior, external-processing terms, prompt/data retention, source permissions, and budget need review before wiring one.
- The order-only model role does not generate natural-language interpretations. Changing that scope would need a separate risk review and must keep factual content server-validated.

## Changed files

- Added `src/backend/cafeflow/assistant_response_service.py`.
- Updated `src/backend/cafeflow/assistant_data_service.py` to expose the existing role/per-group permission check for reuse before orchestration.
- Updated `src/backend/cafeflow/assistant_views.py` to call the orchestrator after fetching data, with no configured LLM or external-processing approval.
- Added `src/backend/cafeflow/test_assistant_response_service.py` and updated `src/backend/cafeflow/test_assistant_data_view.py` for the repeated permission check.
- Added this document.

CF-012A contract, database models/schema, migrations, provider settings, CF-006 behavior, and the unavailable policies for news/movements are unchanged.
