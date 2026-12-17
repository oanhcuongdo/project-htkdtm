CREATE SCHEMA IF NOT EXISTS reporting;

-- One row per plan. Older versions remain available through the application history.
CREATE VIEW reporting.v_procurement_plan_summary AS
SELECT
    plan.id AS plan_id,
    plan.name AS plan_name,
    plan.owner_id AS plan_owner_id,
    plan.commodity,
    plan.planned_for,
    plan.created_at AS plan_created_at,
    plan.plan_version,
    plan.quantity_kg AS planned_quantity_kg,
    plan.budget_vnd AS planned_budget_vnd,
    scenario.id AS snapshot_id,
    scenario.revision AS snapshot_revision,
    scenario.created_at AS snapshot_created_at,
    scenario.snapshot ->> 'schema_version' AS snapshot_schema_version,
    CASE
        WHEN scenario.id IS NULL THEN 'no_current_snapshot'
        WHEN payload.snapshot IS NULL THEN 'unsupported_snapshot_schema'
        ELSE 'ready'
    END AS snapshot_status,
    payload.snapshot ->> 'selection_mode' AS selection_mode,
    (payload.snapshot ->> 'reference_at')::timestamptz AS reference_at,
    (payload.snapshot #>> '{cost,quantity_kg}')::numeric AS quantity_kg,
    (payload.snapshot #>> '{cost,budget_vnd}')::numeric AS budget_vnd,
    (payload.snapshot #>> '{cost,reference_price_vnd_per_kg}')::numeric AS reference_price_vnd_per_kg,
    (payload.snapshot #>> '{cost,reference_cost_vnd}')::numeric AS reference_cost_vnd,
    (payload.snapshot #>> '{cost,budget_delta_vnd}')::numeric AS budget_delta_vnd,
    (payload.snapshot #>> '{cost,budget_delta_pct}')::numeric AS budget_delta_pct,
    (payload.snapshot #>> '{cost,over_budget}')::boolean AS over_budget,
    (payload.snapshot #>> '{price,price_observation_id}')::bigint AS price_observation_id,
    (payload.snapshot #>> '{price,revision}')::integer AS price_revision,
    payload.snapshot #>> '{price,series_code}' AS price_series_code,
    payload.snapshot #>> '{price,price_type}' AS price_type,
    payload.snapshot #>> '{price,trace,source_code}' AS price_source_code,
    (payload.snapshot #>> '{price,value}')::numeric AS price_value,
    payload.snapshot #>> '{price,currency}' AS price_currency,
    payload.snapshot #>> '{price,unit}' AS price_unit,
    (payload.snapshot #>> '{price,effective_date}')::date AS price_effective_date,
    payload.snapshot #>> '{price_freshness,status}' AS price_freshness_status,
    (payload.snapshot #>> '{fx,fx_observation_id}')::bigint AS fx_observation_id,
    (payload.snapshot #>> '{fx,revision}')::integer AS fx_revision,
    payload.snapshot #>> '{fx,trace,source_code}' AS fx_source_code,
    payload.snapshot #>> '{fx,currency_code}' AS fx_currency_code,
    payload.snapshot #>> '{fx,rate_type}' AS fx_rate_type,
    (payload.snapshot #>> '{fx,value}')::numeric AS fx_vnd_per_currency_unit,
    (payload.snapshot #>> '{fx,effective_at}')::timestamptz AS fx_effective_at,
    (payload.snapshot ->> 'fx_effective_date')::date AS fx_effective_date_ict,
    (payload.snapshot ->> 'fx_price_date_delta_days')::integer AS fx_price_date_delta_days,
    payload.snapshot #>> '{fx_freshness,status}' AS fx_freshness_status
FROM public.procurement_purchaseplan AS plan
LEFT JOIN LATERAL (
    SELECT saved.id, saved.revision, saved.created_at, saved.snapshot
    FROM public.procurement_scenariosnapshot AS saved
    WHERE saved.plan_id = plan.id AND saved.plan_version = plan.plan_version
    ORDER BY saved.revision DESC
    LIMIT 1
) AS scenario ON TRUE
LEFT JOIN LATERAL (
    SELECT scenario.snapshot WHERE scenario.snapshot ->> 'schema_version' = '1.0'
) AS payload ON TRUE;

-- One row per budget alert, including events from older scenarios.
CREATE VIEW reporting.v_procurement_alerts AS
SELECT
    event.id AS alert_id,
    scenario.plan_id,
    scenario.id AS snapshot_id,
    scenario.revision AS snapshot_revision,
    scenario.plan_version AS snapshot_plan_version,
    event.rule_version,
    event.alert_type,
    event.priority,
    event.status,
    event.created_at AS alert_created_at,
    event.updated_at AS alert_updated_at,
    assignment.assignee_id
FROM public.alerts_alertevent AS event
JOIN public.procurement_scenariosnapshot AS scenario ON scenario.id = event.scenario_id
LEFT JOIN public.alerts_alertassignment AS assignment ON assignment.alert_id = event.id
WHERE event.alert_type = 'procurement_budget_exceeded';

REVOKE ALL ON reporting.v_procurement_plan_summary, reporting.v_procurement_alerts FROM PUBLIC;
