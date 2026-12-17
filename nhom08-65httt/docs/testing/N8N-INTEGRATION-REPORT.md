# CafeFlow n8n Integration Report

Date: 2026-12-11
Scope: repository inspection and isolated staging deployment. No production Collector, migration, workflow activation, credential or production database operation was performed.

## Outcome

The project handover records manual execution PASS for all three workflows; all remain inactive. This report distinguishes that handover evidence from static configuration review and Django tests. It does not claim scheduled execution or n8n error-path execution passed.

The isolated backend and n8n staging services were started, and staging API collector/status endpoints passed direct HTTP checks. The existing `src/.env` was not changed. A separate staging token was used in the ignored, mode-600 staging env file. An earlier report snapshot predates n8n UI setup; the later `docs/CF006-HANDOVER.md` records manual PASS for all three workflows. No execution log, credential inspection, n8n error-injection result, retry trace, or timeout trace is included in the repository evidence reviewed for this update. No production runtime or data was touched.

### Follow-up review and isolated staging scaffold (2026-12-11)

The previous report and `CF006-TEST-REPORT.md` were re-read. The latter records the prior isolated test run (446 Django tests and 8 mocked collector scenarios passing); those prior results are not claimed as a new run here. The backend routes, token checks, API response fields, workflow paths/methods and schedules were checked again; no additional backend or routing defect was found.

Prepared and then started an isolated staging Compose project after user approval:

- `src/compose.n8n-staging.yaml` defines separate PostgreSQL, Django and n8n services. It requires a unique `STAGING_PROJECT`, which namespaces both new volumes and both named networks. The database network is internal and shared only by `db` and `web`; n8n can reach `web` on a separate automation network but cannot join the database network.
- Staging ports default to loopback-only `127.0.0.1:18000` (Django) and `127.0.0.1:15678` (n8n). There is no published PostgreSQL port.
- The staging `web` service has an explicit database host of `db` and receives only the staging DB settings. Its startup command runs migrations against that isolated service. It has no reference to the existing Compose project or production DB host.
- `src/n8n/staging.env.example` contains placeholders only. The ignored `src/n8n/.env.staging` was created with mode `600`; the existing `src/.env` was not edited. n8n does not receive the backend token as an environment variable; it must be entered into an n8n Header Auth credential through the UI.
- Compose validation passed with both the example file and the staging env file. The project uses `cafeflow-n8n-staging-20261211-16ce6df7`.

Before creation, Docker container/volume/network names and local ports were inspected. The selected project resources were absent, and ports 18000/15678 were free. A previous PostgreSQL test-cluster start attempt showed port 5432 was occupied; staging uses a private Compose DB network and publishes no PostgreSQL port.

### Approved staging deployment results (2026-12-11)

The user approved isolated staging creation. Docker resources and local ports were inspected before startup. No existing names matched the chosen project, and loopback ports `18000` and `15678` were free. A local `src/n8n/.env.staging` was created exclusively with mode `600`; it is ignored by Git and its values are not included here.

| Component | Result |
|---|---|
| Compose project | `cafeflow-n8n-staging-20261211-16ce6df7` |
| PostgreSQL | New `postgres:17` container, healthy; DB/user `cafeflow_staging`; no host port published; fresh volume `cafeflow-n8n-staging-20261211-16ce6df7_postgres-data`; initially zero public tables before backend startup. |
| Backend | New image/container; `POSTGRES_HOST=db`; Django verified database name/user as `cafeflow_staging`; 230 migrations applied to this new staging DB; `manage.py check` passed. |
| Networks | New internal data network shared by DB/backend, and new automation network shared by backend/n8n. n8n is not attached to the DB network. |
| n8n | `n8nio/n8n:1.106.3`, running with fresh `..._n8n-data` volume, local-only port `127.0.0.1:15678`; HTTP UI check returned 200. The subsequent handover records manual PASS for the three workflows. Import and execution details are not independently evidenced in this repository. |
| Backend UI | Bound to `127.0.0.1:18000`. PostgreSQL is not published to the host. |

No existing container, volume, network or `.env` was changed or deleted. No production connection was configured in the staging Compose file.

### Staging API and collection test results

| Test | Result | Evidence |
|---|---|---|
| Giacaphe status request without token | **PASS** | `403 forbidden` from staging backend. |
| Giacaphe status request with wrong token | **PASS** | `403 forbidden`. |
| Giacaphe status request with staging token | **PASS** | `200`; before collection, no successful run was present and `is_stale=true`, threshold `36`. |
| Collector request without/wrong token | **PASS** | Both returned `403 forbidden`; collector was not invoked. |
| Collector request with staging token | **PASS** | One staging call returned `200`, run `1`, `succeeded`; 20 rows received/created, 0 revised, 0 unchanged, 0 rejected. |
| Repeat Giacaphe collector request | **PASS** | Second staging call returned `200`, run `3`, received 20, created 0, revised 0, unchanged 20, rejected 0. DB remained at 20 records / 20 distinct URLs / 0 duplicate URL groups. |
| ICO request without/wrong token | **PASS** | Both returned `403 forbidden` before invoking ICO collection. |
| ICO request with staging token | **PASS** | One staging call returned `200`, run `2`, `succeeded`; 7 rows received, 35 created, 0 revised, 0 unchanged, 0 rejected. |
| Freshness after successful collection | **PASS** | `200`, latest status `succeeded`, `is_stale=false`, threshold `36`. |
| Stored metadata safety | **PASS** | 20 Giacaphe records in staging; all `content_excerpt` values are empty. |
| n8n-to-backend service network | **PASS** | From the n8n container, status and POST endpoints resolved at `http://web:8000`; both returned 403 without a token, proving connectivity while ensuring no collector run. |
| Manual execution of the three workflows | **PASS (handover evidence)** | `docs/CF006-HANDOVER.md` states each workflow passed manual execution. Detailed n8n execution records are not present in the repository, so no run-specific payload/branch claim is made. |
| Scheduled execution | **NOT TESTED** | JSON contains daily schedule triggers, but all workflows are inactive and no automatic execution is reported. |
| n8n retry, timeout and error branches | **NOT TESTED at runtime** | JSON/code and Django tests establish configured/implemented behavior only; no n8n execution trace demonstrates these cases. |

### Workflow execution evidence

Per `docs/CF006-HANDOVER.md`, all three workflows passed manual execution and remained inactive. This update does not repeat those executions. The handover does not include individual execution IDs, timestamps, response payloads, or branch-by-branch results. The PASS claim therefore applies to the reported manual success runs only.

## Backend contract verified from code

All internal endpoints are registered in `src/backend/cafeflow/urls.py` and implemented in `src/backend/market/internal_views.py`. They use `X-Internal-Token`, read `N8N_INTERNAL_TOKEN` from the backend process environment, and compare the values with `hmac.compare_digest`. The views disable DRF authentication and permissions; this shared token is the endpoint guard.

Local host URLs below use the Compose web port default `8000`. Workflow URLs use Compose DNS name `web` and work only when n8n and web are attached to the same Compose network.

| Endpoint | Method and payload | Success | Errors |
|---|---|---|---|
| `http://127.0.0.1:8000/api/v1/internal/collectors/giacaphe-news/` | `POST`, JSON `{}` only | `200`, run/source/status/counts and timestamps | `400 invalid_payload`, `403 forbidden`, `409 collection_locked`, `502 collection_failed`, `503 internal_token_not_configured`; unsupported method `405` |
| `http://127.0.0.1:8000/api/v1/internal/collectors/giacaphe-news/status/` | `GET`, no body | `200`, latest run status, last successful collection, threshold hours and `is_stale` | `403 forbidden`, `503 internal_token_not_configured` or `collector_status_unavailable`; unsupported method `405` |
| `http://127.0.0.1:8000/api/v1/internal/collectors/ico/` | `POST`, `{}` or optional `{"month":"YYYY-MM"}`; arbitrary URL is rejected | `200`, run/source/status/counts and timestamps | `400 invalid_payload`, `403 forbidden`, `409 collection_locked`, `502 collection_failed`, `503 internal_token_not_configured`; unsupported method `405` |

Header for each call: `X-Internal-Token: <value held in n8n credential>`. The secret value is not stored in workflow JSON. The ICO error response was changed to a fixed generic detail so upstream exception text is not returned to n8n.

## Compose and credential findings

| Component | Repository configuration | Status / risk |
|---|---|---|
| `db` (original `src/compose.yaml`) | `postgres:17`; DB credentials from existing `.env`; named `postgres-data` volume; no host port | **Not started or used in this task.** Existing project/volume was left untouched. |
| `web` (original `src/compose.yaml`) | Django; `POSTGRES_HOST=db`; original `127.0.0.1:8000`; startup runs migrations | **Not started or used in this task.** Its automatic migration was the reason a separate staging Compose file was created. |
| `n8n` (original `src/compose.yaml`) | `n8nio/n8n:1.106.3`; original `127.0.0.1:5678`; persistent `n8n-data` | **Not started or used in this task.** The isolated staging n8n uses port 15678 and a different volume. |
| Header credential | Each workflow JSON references `httpHeaderAuth`, ID `cafeflow-internal-token`, name `CafeFlow Internal Token` | Manual workflow PASS is recorded by the handover, but the credential record/value was not inspected for this documentation update. |
| Backend token | Existing `src/.env` was not changed. The separate ignored `src/n8n/.env.staging` supplied the staging backend token. | Staging API auth passed direct checks. The repository does not independently prove the n8n credential value; the handover's manual PASS is the available evidence of successful workflow execution. |

The original Compose file declares no explicit network and its fixed project can reuse existing volumes. It was not invoked for runtime operations. Staging uses its own networks and resources described above.

Starting `n8n` with normal dependency handling in the original Compose project can start `web` and `db` and run migrations against its existing named volume. Do not use that project for these tests; the new staging project is the only one started.

## Workflow review

| Workflow | Trigger and endpoint | Auth, error handling and schedule | Status |
|---|---|---|---|
| `giacaphe-news-daily-collection.json` | Daily at 08:45; manual trigger; `POST http://web:8000/api/v1/internal/collectors/giacaphe-news/`, body `{}` | Header Auth reference; 60 s HTTP timeout; `retryOnFail=false`; checks HTTP 200 and `body.status == succeeded`; failure branch reports status and machine code; timezone `Asia/Ho_Chi_Minh` | Manual success PASS per handover; inactive. Schedule, timeout and error branch not runtime-tested. |
| `giacaphe-news-freshness-monitor.json` | Daily at 09:15; manual trigger; `GET http://web:8000/api/v1/internal/collectors/giacaphe-news/status/` | Header Auth reference; 15 s HTTP timeout; `retryOnFail=false`; checks HTTP 200, `is_stale == false`, latest run `succeeded`; otherwise stop-and-error; timezone `Asia/Ho_Chi_Minh` | Manual success PASS per handover; inactive. Schedule, timeout and stale/error branch not runtime-tested. |
| `ico-daily-collection.json` | Daily at 08:30; manual trigger; `POST http://web:8000/api/v1/internal/collectors/ico/`, body `{}` | Header Auth reference; 60 s HTTP timeout; `retryOnFail=true`, `maxTries=3`, wait 5 s; checks HTTP 200 and succeeded status; failure branch reports status and machine code; timezone `Asia/Ho_Chi_Minh` | Manual success PASS per handover; inactive. Schedule, timeout, retries and error branch not runtime-tested. |

All three JSON files set `active=false`. Their daily schedule settings are configuration only; no schedule was activated or tested. The handover confirms the workflows remained inactive after manual tests.

## Error, retry, timeout and logging review

The statuses below separate implementation/configuration, evidence of an executed test, and remaining work. “Automated test” means a Django test, not an n8n execution.

| Case | Present in JSON/code | Executed evidence | Status / limitation |
|---|---|---|---|
| HTTP non-200 response | Each HTTP node requests full response with `neverError`; the following IF checks status 200 and collector status. A false result goes to Stop And Error. | Django tests cover internal ICO 400/403/409/502/503 responses; staging direct API checks cover missing/wrong token 403 and authorized requests. Handover reports manual workflow success only. | API outcomes are tested; n8n's non-200 branch has **not** been run. |
| Invalid request data | ICO endpoint rejects arbitrary URL, malformed/out-of-range/future month, and wrong body shape with `400 invalid_payload`. Workflow sends fixed `{}`; no variable user input is passed. | `test_internal_ico.py` covers arbitrary URL, malformed month, list body and future month; collector is asserted not called. | **Automated Django tests PASS**. n8n invalid-input branch is not applicable to its fixed body and was not run. |
| Upstream collector failure / error message | ICO endpoint maps collection exceptions to generic `502 collection_failed`; ICO n8n error text uses HTTP status and machine code, not upstream detail. Giacaphe node similarly uses status/code. Freshness monitor emits a fixed stale/unavailable message. | Django `test_returns_502_when_upstream_collection_fails` asserts generic detail and no raw parser error. Historical ICO document `docs/kiem-chung-ico.md` records a collector connection-failure run, outside n8n. | Sanitization and collector failure are tested at code/API level; workflow error branches are **not tested**. |
| API lock conflict | ICO collector uses advisory lock; endpoint maps already-running to `409 collection_locked`. | Django `test_returns_409_when_advisory_lock_is_already_held`; earlier ICO verification documentation also records a lock check. | Backend/API path has automated evidence; n8n 409 branch is **not tested**. |
| HTTP timeout / API never responds | Workflow HTTP timeouts: Giacaphe 60 s, freshness 15 s, ICO 60 s. ICO downloader uses connect/read timeout `(5, 15)` seconds and urllib3 retry total 2 for GET status codes 500/502/503/504. | No n8n timeout/non-response trace is present. Historical collector connection failure does not establish timeout behavior. | Configuration/code present; timeout behavior is **not tested end-to-end**. |
| n8n retry | ICO HTTP node has retry enabled, maxTries 3, wait 5 s; the other two have retry disabled. | No n8n retry trace is present. | Configuration only; exact error classes retried and runtime retry behavior remain **unverified**. |
| Logging / notification | Workflow settings save success and error execution data; success path uses NoOp. Django collector persists `CollectionRun`; ICO collector stores exception type/message internally, while the endpoint response is generic. | Staging API and collection results are recorded in integration report; manual workflow executions are reported by handover. | Execution history and DB logging mechanisms exist. No notification destination/node is configured; notifications are **not implemented**. Retention/pruning behavior was not verified from the staging UI. |
| No response / transport error | An HTTP node transport failure can fail the node; ICO has node retry configured, Giacaphe/freshness do not. No dedicated Error Trigger/notification workflow appears in the three JSON files. | No n8n no-response execution evidence. | Workflow-level recovery/notification is **not implemented** beyond ICO node retry and n8n failed-execution history. |

The JSON error branches are static evidence, not proof that the branches executed. The manual PASS reports establish successful manual runs only; they do not establish the error, timeout, retry or schedule cases.

## ICO run 5 output and count reconciliation

The handover reports this successful output:

| run_id | source | status | HTTP | raw document | rows received | created | revised | unchanged | rejected |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | ico | succeeded | 200 | 1 | 7 | 0 | 0 | 35 | 0 |

This apparent mismatch is explained by the collector's units, not by a proven count defect:

- `market.collection.collect_ico()` sets `rows_received` to the number of valid daily date rows plus rejected source rows. With `rejected_count=0`, the reported 7 are seven valid dates from the PDF.
- `market.ico.SERIES` defines five price series. Each valid date row contains one value for each of those five series.
- `publish_prices()` increments created/revised/unchanged once per `(date, series)` price observation. Thus seven dates represent 7 × 5 = 35 observations.
- With zero created, revised and rejected, `unchanged_count=35` is consistent with all five observations on each of the seven dates already matching current data.

The earlier staging result in this report records ICO run 2 with 7 rows received, 35 created, and 0 unchanged. That result has the same unit conversion (7 daily rows to 35 price observations) and is compatible with first-time insertion, while run 5's counts are compatible with a later unchanged collection. The available report does not prove that run 2 and run 5 used identical PDF bytes or a particular database sequence, so no stronger link is asserted. No code change is indicated by the available evidence.

No workflow contains the token literal. Credential references alone do not prove that the matching n8n credential exists or has the correct header/value.

## Repository changes from the earlier staging implementation

- `src/backend/market/internal_views.py`: ICO 502 responses now return generic `ICO collection failed.` detail rather than exception text.
- `src/backend/market/tests/test_internal_ico.py`: asserts error text is not exposed.
- `src/backend/market/tests/test_internal_giacaphe_news.py`: adds coverage that a recent failed run is reported even when an earlier successful run is still within the freshness threshold.
- `src/n8n/workflows/giacaphe-news-freshness-monitor.json`: specifies GET and fails when the latest collection did not succeed, even if the last successful collection is less than 36 hours old.
- `src/n8n/workflows/ico-daily-collection.json`: no longer embeds response `detail` in the execution error.
- `src/compose.n8n-staging.yaml`: new isolated staging-only Compose definition; running only under the unique approved project.
- `src/n8n/staging.env.example`: new staging variable template with placeholders; contains no secrets.
- `src/n8n/.env.staging`: local ignored staging secrets file, mode 600; secret values are intentionally not reported.
- `docs/testing/N8N-INTEGRATION-REPORT.md`: this report.

The staging Compose and example env files and the initial integration report were created during the earlier staging implementation. The current review changed documentation only: this report and `docs/CF006-HANDOVER.md`. No Python, JavaScript, or workflow JSON file was changed, and no CF-012 file was edited.

## Verification results

| Check | Result | Evidence / limitation |
|---|---|---|
| Django system check | **PASS** | `manage.py check` passed inside the staging backend container after migrations. |
| Workflow JSON parse and static assertions | **PASS** | All three JSON files parse; each remains inactive, uses the expected timezone and has a credential reference without an embedded token. Methods and paths match the route code. |
| Isolated staging Compose validation | **PASS** | `docker compose ... config --quiet` passed with both example and actual staging env file. |
| Python syntax parse | **PASS** | `internal_views.py` and the two related test modules parse successfully. |
| `git diff --check` | **PASS** | No whitespace errors. |
| Internal endpoint Django tests | **PASS (prior test report); later targeted attempt BLOCKED** | `CF006-TEST-REPORT.md` records 446 Django tests passing, including internal endpoint tests. A later targeted run discovered 22 tests but could not start its isolated PostgreSQL test server (the earlier report records a bind/startup issue); that attempt is not a failing test result and does not supersede the prior passing suite. No tests were rerun for this documentation update. |
| Docker staging runtime and service network | **PASS** | Only the new staging project was started. PostgreSQL is healthy; backend and n8n run on staging networks. n8n resolved `web` and received expected 403s without a token. |
| Token authentication against running staging APIs | **PASS** | Missing and wrong headers return 403; configured staging token returns status/collector success. Token value was not printed. |
| Manual n8n workflow execution | **PASS (handover evidence)** | Handover lists all three workflows as manually PASS. Execution details are not included in reviewed repository files. |
| Retry, timeout and error-branch runtime behavior | **NOT TESTED** | Configured values and branches are visible in workflow JSON; no runtime fault-injection or execution trace was found. |
| Production collector or workflow activation | **NOT TESTED / intentionally withheld** | No production data operation or activation was performed. |

## Remaining verification and acceptance limits

- Manual execution PASS is available from the handover, but run-specific n8n execution records and credential details were not found in the repository.
- Scheduled execution, n8n retry behavior, HTTP timeout/non-response, HTTP error branches and stale-monitor failure branch remain untested at runtime.
- No notification destination or notification node is configured.
- Mobile browser rendering and authenticated production API comparison remain untested, as recorded in `CF006-TEST-REPORT.md`.
- Production collection and activation were intentionally not performed.

## Git safety

**Git status snapshot from the original report preparation (2026-12-11):** no files were staged, committed or pushed at that check. This records the earlier check only; it is not the current repository status. Migrations and one Collector run occurred only in the newly created staging database. No production database operation, production Collector, workflow activation, existing container/volume/network modification, cleanup, or edit to `src/.env` occurred. Existing CF-006 and CF-012 work was preserved at that time.

## CF-006 scope and commit candidates

This is a scope inventory from the Git worktree reviewed before the later CF-006 staging operation. It is a historical snapshot, not a statement of current Git status or staging state, and it is not an ownership determination for mixed-purpose files.

### CF-006 candidates for a later dedicated commit

- Documentation: `docs/CF006-HANDOVER.md`, `docs/testing/CF006-TEST-REPORT.md`, `docs/testing/N8N-INTEGRATION-REPORT.md`.
- News/backend: `src/backend/cafeflow/news_api.py`, `news_read.py`, `test_news_api.py`, `test_news_pages.py`, `views.py`; `src/backend/market/giacaphe_news.py`, `news_collection.py`, `management/commands/collect_giacaphe_news.py`, `tests/test_giacaphe_news.py`, `tests/test_internal_giacaphe_news.py`, `tests/test_news_collection.py`, `tests/test_internal_ico.py`.
- News/integration UI: `src/backend/static/cafeflow/news.css`, `src/backend/templates/cafeflow/news_detail.html`.
- n8n staging/integration: `src/compose.n8n-staging.yaml`, `src/n8n/staging.env.example`, and the three workflow JSON files under `src/n8n/workflows/`.

`src/backend/cafeflow/urls.py` and `src/backend/templates/base.html` currently mix CF-006 routes/navigation with Assistant and logout changes. They are not safe to include wholesale in a CF-006 commit without separating and reviewing their diff hunks. `src/backend/market/internal_views.py` contains CF-006 ICO and Giacaphe collector integration changes. `src/backend/cafeflow/test_price_history.py` is modified but is not clearly attributable to CF-006 from the current handover; treat it as ownership-unconfirmed and exclude pending owner confirmation. The user has not authorized staging or committing in this task.

### Present in the worktree but outside this CF-006 report scope

- CF-012 Assistant documentation: `docs/cf-012a-assistant-api-contract-proposal.md`, `docs/cf-012d-assistant-data-service.md`, `docs/cf-012e-assistant-real-data.md`, `docs/cf-012f-assistant-response-orchestration.md`, `docs/cf-012g-assistant-evidence-fallback.md`, `docs/cf-012h-final-testing-security-demo.md`.
- CF-012 Assistant implementation: `src/backend/cafeflow/assistant_data_service.py`, `assistant_question_groups.py`, `assistant_question_router.py`, `assistant_response_service.py`, `assistant_views.py`.
- CF-012 Assistant tests/assets: `src/backend/cafeflow/test_assistant_data_service.py`, `test_assistant_data_view.py`, `test_assistant_question_groups.py`, `test_assistant_question_router.py`, `test_assistant_response_service.py`, `test_assistant_ui.py`; `src/backend/static/cafeflow/assistant.css`, `assistant.js`; `src/backend/templates/cafeflow/assistant.html`.
- Other or ownership-unconfirmed worktree files: `AGENTS.md`, `src/backend/cafeflow/test_logout.py`, `src/backend/cafeflow/test_price_history.py`, and any changes in the mixed-purpose files identified above that are unrelated to CF-006. Preserve these unless their owners explicitly request otherwise.

At the time of this inventory, the CF-006 candidates were unstaged modifications/untracked files alongside the outside-scope files above. This historical note does not describe the current index. Re-check live `git status` and each candidate diff before any later commit; do not include mixed-purpose files wholesale.
