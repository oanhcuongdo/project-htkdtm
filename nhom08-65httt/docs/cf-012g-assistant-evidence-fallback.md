# CF-012G — Assistant Evidence and Fallback

> Hồ sơ tại mốc triển khai ban đầu. Với cấu hình, ví dụ và hành vi sau review tích hợp, xem [hợp đồng Assistant v1](cf-012a-assistant-api-contract-proposal.md). Kết quả lịch sử áp dụng cho snapshot nêu trong từng hồ sơ.

## Current evidence structure

The repository does not define or approve an API evidence schema. The CF-012A document is explicitly a proposal and says evidence identifiers, URL policy, timestamp format, and freshness vocabulary still need team agreement. CF-012G therefore leaves it unchanged.

The actual internal source projection is `AssistantDataRecord` in `cafeflow/assistant_data_service.py`:

- `label`, `value`, `unit`
- `source`, optional validated `source_url`
- `observed_at` (effective/observed time; a `date` for coffee prices and aware `datetime` for FX)
- optional `retrieved_at` (collection time)
- `is_stale`, `freshness_status`
- tuple `attributes` for group-specific identifiers such as series, currency, `rate_type`, and source code

Each record remains separate. Coffee series are not combined, FX currencies/rate types are not combined, and data freshness keeps collection timestamps separate from observation effective timestamps. Current thresholds are unconfigured; the backend emits `freshness_status="threshold_unconfigured"` and `is_stale=None`.

## Backend evidence verification

The Data Service is the evidence authority. Before returning records it checks access, filters persisted observations using the existing validation rules, rejects invalid/non-positive/non-finite market values and missing required source/series/currency/time fields, and omits unvalidated source URLs. News and movements remain `policy_pending` and do not query their content/observations.

The response orchestrator verifies that an `available` result belongs to the routed group, contains records of the expected internal type, and satisfies the existing group-specific record invariants before it can be answered or sent to an injected model. Invalid or incomplete evidence fails closed to `unavailable` with no evidence cards and no LLM call. Empty results also remain unavailable.

The model receives no evidence values, URLs, sources, timestamps, or freshness fields. Its closed output schema can return only the ordering of local IDs (`r1`, `r2`, …). The backend requires an exact permutation with each supplied ID once and maps those IDs back to the original record objects. Unknown, duplicate, omitted, or extra output fields fail validation. The model cannot construct or edit evidence.

The UI renders one evidence card per backend record and explicitly distinguishes backend facts from optional AI-assisted ordering. Value, unit, source, effective time, collection time, freshness status and `is_stale` are shown from the record; missing optional values are labeled as unrecorded, never inferred. An unavailable result shows no evidence card or market number.

## Fallback states

| Condition | Result |
| --- | --- |
| Router unsupported | Existing unsupported fallback; no data/LLM call |
| Router ambiguous, empty, or invalid | Clarification response; no data/LLM call |
| No records, mismatched group, invalid evidence, or policy pending | `unavailable`; no LLM call |
| Permission denied | Existing login redirect or 403 before market query/model invocation |
| Data Service failure | Generic unavailable message; internal error text is not displayed |
| LLM absent or external processing not approved | Deterministic backend answer/order |
| LLM timeout/provider failure/invalid JSON | Original records and deterministic answer; internal `llm_status` records the fallback class |
| LLM schema/ID invalid | Original records and deterministic answer; invalid output is discarded |

No fallback changes unavailable into answered. `llm_status` remains an internal orchestration diagnostic and is not added to an API response or to the CF-012A contract.

## Scope and remaining limits

- `coffee_prices`, `exchange_rates`, and `data_freshness` can answer only from valid records returned by the permission-checked service.
- `market_movements` remains unavailable pending Huy's approved comparison definition.
- `market_news` remains unavailable pending source-use confirmation from Huy/Hiệp; no excerpt or analysis is read or sent.
- No provider is configured and the view does not approve external processing. Provider terms, data retention, source permissions, budget, and transport logging/timeout behavior remain prerequisites before real provider wiring.
- Internal record shape is not an approved API schema. Hiếu/team must agree on evidence/freshness mapping before any endpoint or public contract is added.

## Tests

The CF-012A–G Assistant suite was run with Django Test Runner against the existing `.venv`: 55 tests passed, including groups/router/UI, Data Service, response ordering/validation/fallback, permissions, and LLMService error parsing. These tests use mocks and do not need PostgreSQL; no test database was created. The suite verifies separate price/rate evidence, exact source-record preservation after model ordering, invalid/missing evidence fallback, unconfigured freshness, unavailable group behavior, safe data/LLM errors, and permission-before-access.

`git diff --check` and an explicit whitespace scan of the untracked CF-012G files passed. No migration or database modification was performed.
