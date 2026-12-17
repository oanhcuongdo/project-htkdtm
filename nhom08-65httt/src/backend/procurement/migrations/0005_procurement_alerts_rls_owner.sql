-- CF-011A / RLS foundation: add plan_owner_id to v_procurement_alerts and explicit Django-Superset mapping.
CREATE OR REPLACE VIEW reporting.v_procurement_alerts AS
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
    assignment.assignee_id,
    plan.owner_id AS plan_owner_id
FROM public.alerts_alertevent AS event
JOIN public.procurement_scenariosnapshot AS scenario ON scenario.id = event.scenario_id
JOIN public.procurement_purchaseplan AS plan ON plan.id = scenario.plan_id
LEFT JOIN public.alerts_alertassignment AS assignment ON assignment.alert_id = event.id
WHERE event.alert_type = 'procurement_budget_exceeded';

CREATE TABLE IF NOT EXISTS reporting.superset_user_mapping (
    superset_username varchar(150) PRIMARY KEY,
    django_user_id integer NOT NULL,
    role_scope varchar(20) NOT NULL CHECK (role_scope IN ('admin', 'analyst')),
    is_active boolean NOT NULL DEFAULT true,
    updated_at timestamp with time zone NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE OR REPLACE VIEW reporting.v_rls_identity AS
SELECT
    superset_username,
    django_user_id,
    role_scope
FROM reporting.superset_user_mapping
WHERE is_active = true;

REVOKE ALL ON reporting.v_procurement_alerts, reporting.superset_user_mapping, reporting.v_rls_identity FROM PUBLIC;
