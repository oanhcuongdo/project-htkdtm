# CF-012E — Deterministic Assistant data answers

> Hồ sơ tại mốc triển khai ban đầu. Với cấu hình, ví dụ và hành vi sau review tích hợp, xem [hợp đồng Assistant v1](cf-012a-assistant-api-contract-proposal.md). Kết quả lịch sử áp dụng cho snapshot nêu trong từng hồ sơ.

**Scope:** development page integration for `coffee_prices`, `exchange_rates`, and `data_freshness`. This is not an LLM integration and does not change the CF-012A API proposal.

## Request flow

1. `assistant_page` requires login and checks the shared Admin/Analyst access rule with `can_read_news()` before calling the router.
2. The deterministic router selects a group. Unsupported or ambiguous questions do not call the data service.
3. For a routed question, `fetch_assistant_data(user, group_id, question)` applies its own role and Django model-view permission checks, validates the group/question and rejects caller-supplied filters, then reads the existing persisted records.
4. The page maps available records into escaped, server-rendered text. It replaces the router's development fixture answer and does not expose internal exceptions. No data is written and no collector, external API, or LLM is called.

The service result consumed by the page is `AssistantDataResult(group_id, availability, records, reason_code)`. Each `AssistantDataRecord` has `label`, `value`, `unit`, `source`, `source_url`, `observed_at`, `retrieved_at`, `is_stale`, `freshness_status`, and string-pair `attributes`. The UI reads these existing fields; it does not invent missing values or timestamps.

## Group behavior

- **`coffee_prices`:** displays each returned series/source record independently, retaining its own value, unit, effective date, collection time, and source. It does not choose a canonical series or combine units/sources.
- **`exchange_rates`:** displays each currency and `rate_type` independently. Cash-buy, transfer-buy, and sell remain separate records. Missing fields are shown as unavailable/unknown, never inferred.
- **`data_freshness`:** displays collection status and start/finish/collection times separately from observation effective and collection times. When the service reports `threshold_unconfigured`, the UI preserves that state and `is_stale=None`; it does not call data fresh or stale.
- **`market_movements` and `market_news`:** continue returning `unavailable` through the existing policy-pending result. The page does not inspect news excerpts or analysis and adds no movement comparison rule.

Empty results, malformed/missing values, and service errors are handled without substituting fixture facts. Service errors produce a generic unavailable message; internal exception details are not rendered.

## Files

- Updated `src/backend/cafeflow/assistant_views.py` to compose deterministic answer text from returned records.
- Updated `src/backend/templates/cafeflow/assistant.html` to render group-specific answer lines and clarify group-specific data separation/freshness.
- Updated `src/backend/static/cafeflow/assistant.css` for the answer-line list.
- Updated `src/backend/cafeflow/test_assistant_data_view.py` for live-group view integration, separate records, missing fields, freshness uncertainty, unavailable groups, and permission-before-access behavior.
- Added this implementation note.

## Decisions still needed

- Huy: confirm whether returning all independently sourced price series is the intended behavior for singular price questions, and define a movement comparison policy before enabling `market_movements`.
- Huy/Hiệp: confirm permitted news metadata/source display before enabling `market_news`; this implementation continues to avoid excerpts and analysis.
- Huy: configure freshness thresholds by data type/source, or confirm the current explicit unknown state is sufficient.
- Hiếu/team: approve any future mapping from internal records to the CF-012A proposal's evidence/freshness fields before a public API is added.

No endpoint, serializer, authentication system, schema, migration, contract, or CF-006 behavior is changed by CF-012E.
