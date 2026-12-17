# CF-012 Assistant — implementation report

> Hồ sơ tại mốc triển khai ban đầu. Với cấu hình, ví dụ và hành vi sau review tích hợp, xem [hợp đồng Assistant v1](cf-012a-assistant-api-contract-proposal.md). Kết quả lịch sử áp dụng cho snapshot nêu trong từng hồ sơ.

**Date:** 2026-12-13
**Result:** Implementation updated; Django test execution remains blocked by PostgreSQL connectivity.

## API implementation

- Added `POST /api/v1/assistant/query/` as `assistant-query-api`; the existing `/assistant/` page remains available.
- The API accepts only a JSON object containing `question`, with 1–500 non-whitespace characters. Unknown fields, including `group_id` and `api_version`, are rejected with HTTP 400 `invalid_request`.
- JSON objects are parsed with duplicate-key detection. For example, a request containing two `question` keys is rejected with HTTP 400 and the error envelope `{code, detail, fields}`, using code `invalid_request`. An API test covers duplicate JSON keys.
- Uses Django session identity, CSRF protection, and the shared `can_read_news()` Admin/Analyst/active-superuser rule. API errors use the confirmed status codes and `{code, detail, fields}` structure.
- The Assistant API applies its custom CSRF middleware after the API view's outer CSRF exemption, so this change is scoped to this endpoint and does not change CSRF handling for other APIs. A bad token returns JSON HTTP 403 `csrf_failed`; an anonymous request with a valid CSRF token reaches authentication and returns JSON HTTP 403 `not_authenticated`.
- Reuses `route_question()`, `fetch_assistant_data()`, and `orchestrate_assistant_response()`. The API is read-only and performs no business writes. Successful responses include status, answer, and evidence; neither request nor response includes `api_version`.
- `CAFEFLOW_ASSISTANT_ENABLED` is defined in `cafeflow/settings.py` using the project convention `os.environ.get("CAFEFLOW_ASSISTANT_ENABLED") == "1"`. Assistant defaults to disabled and is enabled only by an explicit environment value of `1`. When disabled, the API returns HTTP 404 with code `assistant_disabled`. Tests cover enabled and disabled behavior.

## Market News / commit 9e50a7b

Commit `9e50a7b` is the branch base. The current signatures are `readable_news()` with no arguments and `filter_news(articles, values)`. Assistant does not call either function. It reads only `ASSISTANT_MARKET_NEWS_FIXTURE`, labeled as synthetic; its response service skips the mock model for news. No real headline or excerpt enters Assistant/LLM data, and news is not combined with prices.

## Test and verification results

| Check | Result | Details |
| --- | --- | --- |
| Django system check | **PASS** | `System check identified no issues (0 silenced).` |
| Python compile | **PASS** | Compiled the three changed Python files (`settings.py`, `assistant_views.py`, `test_assistant_api.py`) in memory. |
| `git diff --check` | **PASS** | No whitespace errors. |
| Duplicate JSON parser smoke check | **PASS** | A single `question` key was accepted; repeated `question` keys raised the duplicate-key validation error. |
| Enable/disable configuration check | **PASS** | Without an environment opt-in, the setting is `False`; with `CAFEFLOW_ASSISTANT_ENABLED=1`, it is `True`. |
| Assistant/API suite | **BLOCKED** | Django discovered 80 tests in the latest run but could not connect to PostgreSQL at `127.0.0.1:5432` while creating the isolated test database (`Operation not permitted`). The tests did not execute; this is not a PASS or FAIL result. |
| Six `BriefIntegrationTests` | **BLOCKED** | All six were blocked before execution while creating the isolated test database, by the same PostgreSQL connection failure at `127.0.0.1:5432`. |

The current `test_assistant_api.py` contains 12 API test methods. They cover a valid response with evidence; the 500-character boundary; invalid question values and unknown fields; malformed JSON; duplicate keys; anonymous and unprivileged requests; Admin, Analyst, and active-superuser access; inactive-superuser denial; CSRF, media type, method, and feature-flag statuses; clarification and no-data responses; retrieval failure; and LLM fallback evidence. These tests are written but have not executed in the latest run because test database creation was blocked. In particular, the CSRF assertions for an invalid token and for an anonymous request with a valid token are covered by the API tests but are not recorded as test execution PASS. The separate smoke checks above are not substitutes for the blocked suite.

No production database was used. No tests blocked during database setup are counted as PASS. The historical 68-test Assistant result from 2026-12-11 applies only to that earlier code snapshot.

## CF-012 files and Git state at report time

The worktree is based on `9e50a7b`. Git reports three **modified** paths:

- `src/backend/cafeflow/settings.py` — CF-012 Assistant enable flag.
- `src/backend/cafeflow/urls.py` — this worktree contains the Assistant import and the `/assistant/` and `/api/v1/assistant/query/` routes. No procurement logout route is present in this worktree diff.
- `src/backend/templates/base.html` — this worktree contains the Assistant navigation link. No procurement logout form is present in this worktree diff.

Git reports these CF-012 paths as **untracked**:

- `docs/cf-012-assistant-test-matrix.md`
- `docs/cf-012-implementation-report.md`
- `docs/cf-012a-assistant-api-contract-proposal.md`
- `docs/cf-012d-assistant-data-service.md`
- `docs/cf-012e-assistant-real-data.md`
- `docs/cf-012f-assistant-response-orchestration.md`
- `docs/cf-012g-assistant-evidence-fallback.md`
- `docs/cf-012h-final-testing-security-demo.md`
- `src/backend/cafeflow/assistant_data_service.py`
- `src/backend/cafeflow/assistant_news_fixture.py`
- `src/backend/cafeflow/assistant_question_groups.py`
- `src/backend/cafeflow/assistant_question_router.py`
- `src/backend/cafeflow/assistant_response_service.py`
- `src/backend/cafeflow/assistant_views.py`
- `src/backend/cafeflow/test_assistant_api.py`
- `src/backend/cafeflow/test_assistant_data_service.py`
- `src/backend/cafeflow/test_assistant_data_view.py`
- `src/backend/cafeflow/test_assistant_question_groups.py`
- `src/backend/cafeflow/test_assistant_question_router.py`
- `src/backend/cafeflow/test_assistant_response_service.py`
- `src/backend/cafeflow/test_assistant_ui.py`
- `src/backend/static/cafeflow/assistant.css`
- `src/backend/static/cafeflow/assistant.js`
- `src/backend/templates/cafeflow/assistant.html`

`urls.py` and `base.html` are mixed-purpose paths in the original worktree; in this CF-012 worktree their diffs contain only the Assistant hunks described above. Procurement logout changes and CF-006 files are outside this report's CF-012 scope. `AGENTS.md` and `test_logout.py` are not present in this worktree.

Nothing is staged, committed, or pushed.
