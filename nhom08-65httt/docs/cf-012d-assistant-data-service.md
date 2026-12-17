# CF-012D Assistant Data Service

> Hồ sơ tại mốc triển khai ban đầu. Với cấu hình, ví dụ và hành vi sau review tích hợp, xem [hợp đồng Assistant v1](cf-012a-assistant-api-contract-proposal.md). Kết quả lịch sử áp dụng cho snapshot nêu trong từng hồ sơ.

**Status:** implemented in development for coffee prices, exchange rates, and collection/data freshness. Market movements and market news remain unavailable pending owner decisions. No API endpoint or serializer was added.

## Permission boundary

`assistant_page` requires a signed-in user and reuses `can_read_news()` for the active Admin/Analyst/superuser role rule. A logged-out user is redirected to the existing news login page; a signed-in user without an allowed active role receives HTTP 403. The view checks access before routing. `fetch_assistant_data()` checks the same role rule again and then checks the Django model view permissions required by the requested group before constructing any market query.

The service accepts only a known group ID, a non-empty question up to 1,000 characters, and no caller-supplied filters. No user-provided model, field, table, SQL, or ORM criteria are accepted. Query errors are converted to the stable internal code `data_source_error`; database diagnostics and `CollectionRun.error` are not returned.

## Implemented groups

### `coffee_prices`

Reuses `market.views.current_prices()` and `data_freshness.valid_market_observations()`. Results are limited to coffee series effective by the reference date, known by the reference time, current, positive, below the existing numeric bound, and attached to a successful run from the same source. Each record retains its own series ID/code, commodity, price type, currency, unit, value, revision, effective date, source, and collection time. Series are never combined. Unknown source URLs are omitted rather than replaced with a guessed URL.

No canonical series is selected: if several valid series exist, they are returned as separate records. Global freshness thresholds are not configured, so each record carries `is_stale=None` and `freshness_status="threshold_unconfigured"`.

### `exchange_rates`

Uses a service-local selector because `market.views.latest_exchange_rates()` does not itself filter failed runs, future effective times, or runs collected after the reference time. The service filters to Vietcombank observations effective and known by the reference time, applies `valid_market_observations()`, and chooses the latest record independently for each source/currency/rate type. `cash_buy`, `transfer_buy`, and `sell` remain separate. The output retains currency code/name, rate type, value, effective time, source URL when validated, and `CollectionRun.collected_at` when present.

No project-wide FX freshness threshold is configured; stale state is therefore unknown, not false. No existing FX API or selector was modified.

### `data_freshness`

Combines the validated price and FX observations above with the latest collection runs for the configured ICO, Vietcombank, and Giacaphe sources. Runs follow the existing source-status convention of latest primary key. Results expose run status and start/finish fields but never substitute `started_at` for `collected_at`, and never include raw errors. The Collection Run API omits the source URL, so this Assistant projection also omits it. Observation records preserve effective and collected times separately.

`source_statuses()` was inspected but not called by the service: it uses the broader `latest_exchange_rates()` selector, which does not apply the Assistant's run/reference-time validation. Thresholds remain unconfigured, so no record is labeled fresh or stale.

## Pending groups

- **`market_movements`:** returns internal `policy_pending` / contract `unavailable` without querying observations. Huy must confirm which series and source to compare, comparison period, and whether the previous observation is the intended period. The service must not derive a movement answer until then. `price_pair_as_of()` and `price_change()` remain available for a later approved rule.
- **`market_news`:** returns internal `policy_pending` / contract `unavailable` without querying news. Existing `can_read_news()`, `readable_news()`, `filter_news()`, and `news_source_url()` were reviewed. The news API only exposes metadata to authorized roles and currently reports `analysis_status="not_analyzed"`, `analysis=null`. CF-012D does not read excerpts or analysis. The source-rights review leaves Giacaphe metadata/excerpt/AI use unconfirmed; Hiệp/Huy must confirm permitted metadata and display use before this group reads records.

## Internal result and contract boundary

`AssistantDataResult` has internal availability values `available`, `no_data`, and `policy_pending`, plus typed source records. These values are **not API contract statuses**. The page maps them to the existing CF-012A proposal statuses: `answered`, `unavailable`, `unsupported`, and `needs_clarification`. No new endpoint, DRF serializer, or public JSON response was created.

The CF-012A proposal does not define child schemas for `evidence` or `data_freshness`. The internal `AssistantDataRecord` is only a service/UI projection and is not declared as either contract field. Before a future endpoint is implemented, Hiếu and the team must approve how these internal source records map to the contract's `evidence` and `data_freshness` fields. CF-012A remains unchanged.

## Read-only and source limits

The service performs ORM reads only. It does not call collectors, external APIs, the LLM service, or `create_market_brief`; it does not write models or use fixture answers as market facts. Price and FX data are already persisted by the existing collection flows. Source rights for price display/republication remain a project-level item in the ICO/source verification documents and should be confirmed before wider deployment.

## Decisions needed from Huy and Hiếu

1. Huy: choose canonical price series/source behavior for singular questions, or confirm returning separate records is acceptable.
2. Huy: approve movement series/source, comparison interval, and missing-period behavior.
3. Huy/Hiệp: confirm rights to display stored Giacaphe metadata and links for Assistant use; confirm any approved news-analysis policy separately.
4. Huy: set freshness thresholds per data type/source, or confirm that only `threshold_unconfigured` is shown.
5. Hiếu: approve the internal record-to-contract mapping for `evidence` and `data_freshness` before any public API is introduced.

## Tests

The Assistant tests cover permission denial before routing/data access, role semantics, valid and missing observations, distinct series/rate types, invalid values/source metadata, unknown freshness thresholds, safe database errors, and that the read path does not call collectors or LLM. News and movement pending paths are verified not to read protected/policy-pending records.
