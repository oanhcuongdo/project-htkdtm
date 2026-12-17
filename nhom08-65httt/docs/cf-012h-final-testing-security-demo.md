# CF-012H — Final testing, security, and demo guide

> Hồ sơ tại mốc triển khai ban đầu. Với cấu hình, ví dụ và hành vi sau review tích hợp, xem [hợp đồng Assistant v1](cf-012a-assistant-api-contract-proposal.md). Kết quả lịch sử áp dụng cho snapshot nêu trong từng hồ sơ.

## Scope and current state

CF-012A–G provide a development-only Assistant page backed by persisted market data. This guide records the integration and test scope at CF-012H. It is not an acceptance of the unfinished provider, business, source-rights, or API-contract decisions listed below.

## CF-012 architecture

| Module | Responsibility |
| --- | --- |
| `assistant_question_groups.py` | Five stable group IDs, descriptions, examples, routing metadata |
| `assistant_question_router.py` | Deterministic classification; unsupported, ambiguous, empty and invalid inputs fail closed |
| `assistant_views.py` | Login/role check, route and service orchestration, safe fallback mapping, server-rendered page |
| `assistant_data_service.py` | Permission-checked read-only projections for coffee prices, FX, and freshness; policy-pending response for movements/news |
| `assistant_response_service.py` | Validates result/group/evidence invariants; optionally validates a closed LLM record-order response and maps IDs to original records |
| `llm_service.py` | Provider-neutral JSON request/error boundary; transport is injected; no provider is configured |
| `templates/cafeflow/assistant.html`, `static/cafeflow/assistant.css`, `assistant.js` | Question form, state/evidence rendering, responsive presentation, loading interaction |

### Request and data flow

1. `login_required` redirects anonymous visitors to the existing login. The view then checks the shared active Admin/Analyst/superuser rule before routing.
2. Unsupported, ambiguous, empty, or invalid questions do not access market data. Routed questions call the Assistant Data Service, which repeats role checks and checks the requested Django model view permissions before market queries.
3. The Data Service returns `AssistantDataResult(group_id, availability, records, reason_code)`. Each `AssistantDataRecord` carries `label`, `value`, `unit`, `source`, optional validated `source_url`, `observed_at`, optional `retrieved_at`, `is_stale`, `freshness_status`, and group-specific `attributes`.
4. The response service accepts only matching, available, non-empty records with expected internal fields. For the three enabled groups it preserves the original record objects. With no configured service or external-processing approval, the view answers deterministically from those records.
5. If a future explicitly approved injection enables an LLM, its closed JSON output may only order local record aliases. The backend verifies the exact ID permutation and resolves it to the original record objects. LLM output cannot provide facts or evidence. The current view injects no LLM service and never enables external processing.

### Data groups and evidence

- **Coffee prices:** each valid price series/source/unit remains a separate record. The view does not pick a canonical series or combine units.
- **Exchange rates:** currency and rate type remain separate. Cash buy, transfer buy, and sell are not combined. Effective and collection times are shown separately.
- **Data freshness:** collection run status/times and observation times remain distinct. The current Assistant Data Service supplies no configured thresholds; records retain `threshold_unconfigured` and `is_stale=None`. A missing `collected_at` is shown as unrecorded.
- **Market movements:** unavailable pending Huy's approved comparison series, interval, and missing-period rule.
- **Market news:** unavailable pending source-use approval from Huy/Hiệp. The Assistant does not inspect excerpts or analysis.

The CF-012A evidence/freshness shape remains a draft proposal. UI cards are a rendering of the existing internal `AssistantDataRecord`, not a new API evidence schema or identifier policy.

## Permissions and security checks

- Anonymous page access redirects to the existing news login.
- Inactive and non-Admin/Analyst users are denied; superuser handling follows `can_read_news()`.
- The view checks role before the router. The Data Service checks role and per-group model permissions before market queries. The response service rechecks before considering LLM work.
- The response service has no ORM access, tools, or database connection. The model receives only question text marked untrusted plus allowlisted category metadata; it receives no numeric value, unit, source, source URL, timestamp, freshness state, revision, raw model object, or database ID.
- Closed output validation rejects wrong schema, extra fields, unknown/duplicate/missing IDs. Timeout, provider error, invalid JSON/schema/ID, or unexpected adapter errors retain deterministic records and do not expose exception text or raw payload.
- No API key is loaded by the Assistant view, no provider/transport is configured, and no request is made to the network. The rendered answer states that current content comes from backend data and contains no AI-generated prose.
- The implementation is read-only. No write endpoint, model, migration, or collector call is part of the Assistant flow.

Prompt instructions cannot make a future model immune to prompt injection. The schema limits its authority to record ordering; user question text cannot alter the permission/data-service path.

## Test results

### Passed without PostgreSQL

The Django Test Runner command below ran **71 tests successfully**, with no system-check issues. These test classes use `unittest.TestCase`/`SimpleTestCase` and mocks; the run did not create a test database:

```sh
cd nhom08-65httt/src/backend
env DJANGO_SECRET_KEY=cf012h-test POSTGRES_PASSWORD=unused .venv/bin/python manage.py test \
  cafeflow.test_assistant_question_groups \
  cafeflow.test_assistant_question_router \
  cafeflow.test_assistant_data_service \
  cafeflow.test_assistant_response_service \
  cafeflow.test_assistant_data_view \
  cafeflow.test_assistant_ui \
  cafeflow.test_llm_service \
  cafeflow.test_market_briefs.BriefOutputTests \
  cafeflow.test_news_analysis_pipeline.NewsAnalysisPipelineTests --noinput
```

Coverage includes Vietnamese/English routing; unsupported/ambiguous/empty inputs; multiple price series and units; multiple currencies/rate types; current/future time predicates and successful-run filter construction; missing collection time; threshold unknown/configured freshness projection; invalid evidence; closed-schema and ID validation; deterministic fallback; news/movement no-call behavior; login/role/model-permission checks; generic service failures; and no network calls from mock transports. Brief-generation output tests, LLMService tests, and the news-analysis pipeline unit tests also passed.

`git diff --check` and a whitespace scan of the CF-012H files passed.

### Blocked PostgreSQL integration tests

`cafeflow.test_market_briefs.BriefIntegrationTests` contains six database-backed tests, including future-effective/collected and failed-run data cases. Django could not connect to PostgreSQL at `127.0.0.1:5432` (`Operation not permitted`) while preparing its isolated test database; those six tests did not run. No database was created or changed and no migration was run. The brief-generation unit tests and news-analysis pipeline tests did run and pass as listed above.

No CF-006 files were changed in CF-012H, so CF-006 regression tests were not selected. The existing local CF-006 modifications remain untouched.

## Demo setup and script

This guide assumes an already initialized, authorized local/demo environment with the Django app and PostgreSQL running, an active Admin or Analyst account, and persisted market data. It does not ask the operator to run migrations or collectors. Do not use `.env` values in screenshots or the demo transcript.

From the repository root, use an already-running Compose stack:

```sh
cd nhom08-65httt/src
docker compose -p cafeflow-demo exec -T web python manage.py check
```

Then log in with the approved demo account and open `http://localhost:8000/assistant/` (use the configured local web port if it differs). The stack's web entrypoint may apply migrations during startup; do not restart/rebuild a stack for this demo unless its database state and deployment process are approved. For an existing local virtual environment, run `manage.py check` and `manage.py runserver` from `nhom08-65httt/src/backend` only after the normal local database configuration is already available.

Suggested walkthrough:

1. Ask **“Giá cà phê Robusta hiện nay là bao nhiêu?”**. When authorized observations exist, demonstrate separate source/series/unit evidence. If none exist, show the unavailable fallback; do not substitute fixture values.
2. Ask **“Tỷ giá USD và EUR hiện nay?”** and show each currency/rate type independently when those records exist.
3. Ask **“Lần thu thập dữ liệu giá cà phê gần nhất?”** and show the collection record. Explain that unknown thresholds remain unknown and a missing collection timestamp is not inferred.
4. Show that only three groups are marked connected. `market_movements` explains that comparison rules are pending; `market_news` explains that source rights are pending. Both stay unavailable.
5. Optionally demonstrate unsupported (“What is the weather in Hanoi?”) and ambiguous (“coffee prices and exchange rates”) questions; neither reads market data.

The demo page separates the three data-connected groups from the two unavailable groups. Current successful answers are deterministic backend renderings; no provider call or AI-generated prose occurs.

## Remaining dependencies and CF-012H limits

- Huy: approve price-series behavior for singular questions, movement comparison semantics, and freshness thresholds by data type/source.
- Huy/Hiệp: confirm news metadata/source rights and any external-processing permission.
- Hiếu/team: approve any evidence/freshness mapping before the CF-012A proposal becomes a public API contract.
- Team/security owner: select a real provider/model, approve terms, retention, budget, allowed prompt data, secret handling, transport timeout/logging, and operational evaluation before enabling provider injection.
- PostgreSQL environment: run the six blocked brief integration tests and a full database-backed regression suite on an approved test database.

CF-012H does not mark the Assistant production-ready. No real provider, approved evidence API schema, movement policy, news rights, or freshness thresholds are present.
