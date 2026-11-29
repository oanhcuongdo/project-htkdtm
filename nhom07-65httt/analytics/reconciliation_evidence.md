# SmartEdu BI reconciliation evidence

## Database reconciliation

- Query: [`reconciliation_queries.sql`](./reconciliation_queries.sql)
- Synthetic fixture: [`reconciliation_seed.sql`](./reconciliation_seed.sql)
- Database: disposable PostgreSQL 14 instance; application and analytics migrations applied through `c1d2e3f4a5b6`.
- Data: synthetic only. It covers approved and incomplete courses, verified skills, failed batches, SANDBOX payment/refund, mature and immature identified views, anonymous views, enrollment and quiz facts, M0/M1/M2 recommendations, and zero-denominator M2 evaluation.
- Execution order on a fresh disposable database:

  ```sh
  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f analytics/reconciliation_seed.sql
  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f analytics/reconciliation_queries.sql
  ```

- Result: **18/18 comparisons matched; 0 mismatches; `all_match = true`**.
- Scope: D2 uses SANDBOX and preserves currency grouping; D1 and D3 cover all environments. All history is included. This verifies view/query logic on synthetic data, not completeness or accuracy of production feeds.
- CI reruns the complete migration and this fixture on PostgreSQL 14, then fails if any of the 18 independent comparisons differs.

| Dashboard KPI | Scope | Independent SQL | Dashboard view | Match |
|---|---|---:|---:|:---:|
| D1 distinct approved courses | Current courses | 2 | 2 | yes |
| D1 failed ETL batches | All batches | 1 | 1 | yes |
| D1 missing fields (%) | Five fields per approved current course | 50% | 50% | yes |
| D1 verified skill coverage (%) | Approved current courses | 50% | 50% | yes |
| D2 gross receipts (minor units) | VND | 15,000 | 15,000 | yes |
| D2 net receipts (minor units) | VND | 13,000 | 13,000 | yes |
| D2 payment transactions | VND | 2 | 2 | yes |
| D2 refunds (minor units) | VND | 2,000 | 2,000 | yes |
| D2 view-to-payment conversion, 7 days (%) | SANDBOX, mature identified views | 50% | 50% | yes |
| D3 NDCG@5 (profile-weighted) | M0 | 0.8 | 0.8 | yes |
| D3 NDCG@5 (profile-weighted) | M1 | 0.6 | 0.6 | yes |
| D3 NDCG@5 (profile-weighted) | M2; zero evaluated profiles | NULL | NULL | yes |
| D3 cohort completion within 30 days (%) | Mature enrollments | 100% | 100% | yes |
| D3 enrollments | All environments | 2 | 2 | yes |
| D3 recommendation CTR (%) | M0 | 50% | 50% | yes |
| D3 recommendation CTR (%) | M1 | 50% | 50% | yes |
| D3 recommendation CTR (%) | M2; zero impressions | NULL | NULL | yes |
| D3 weighted quiz average | Joined enrollment activity | 46.666667 | 46.666667 | yes |

The M2 NULL results are intentional: the synthetic M2 records have no evaluated profiles or impressions, so the dashboard does not divide by zero or report a fabricated zero rate.

## Superset MCP experiment log

1. Searched the session's available MCP tools for Superset query and chart-creation support. No Superset MCP server or Superset query/chart tool was available. A generic chart renderer is not connected to Superset or the analytics database and was not counted as a Superset test.
2. Searched the repository for Superset MCP configuration. No Superset MCP endpoint/configuration was found.
3. **Not performed:** MCP connection, query through MCP, Superset chart creation through MCP, and MCP screenshot capture. No screenshot is attached because no Superset MCP/UI chart operation was performed; fabricating one would misstate the test.
4. The SQL reconciliation above is a direct PostgreSQL test, not a Superset MCP test. The existing local Superset service was not modified or used for this experiment.

**Conclusion:** reconciliation is validated against migrated dashboard views using the documented synthetic fixture. Superset MCP functionality and a live dashboard chart remain unverified in this environment.
