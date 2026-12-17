-- Idempotent Superset metadata setup for Procurement dynamic RLS (sandbox/DEMO).
-- Preconditions:
--   1. Superset FEATURE_FLAGS["ENABLE_TEMPLATE_PROCESSING"] = True
--   2. Target database has reporting.v_rls_identity, reporting.v_procurement_plan_summary,
--      and reporting.v_procurement_alerts (migration procurement.0005_procurement_alerts_rls_owner).
--   3. Datasets v_procurement_plan_summary and v_procurement_alerts are registered in `tables`.
-- Usage:
--   psql -U <superset_meta_user> -d <superset_meta_db> -v ON_ERROR_STOP=1 -f rls_procurement_setup.sql

BEGIN;

DELETE FROM rls_filter_roles
WHERE rls_filter_id IN (
    SELECT id FROM row_level_security_filters WHERE group_key = 'procurement_rls'
);

DELETE FROM rls_filter_tables
WHERE rls_filter_id IN (
    SELECT id FROM row_level_security_filters WHERE group_key = 'procurement_rls'
);

DELETE FROM row_level_security_filters
WHERE group_key = 'procurement_rls';

INSERT INTO row_level_security_filters (name, description, filter_type, group_key, clause)
VALUES
  (
    'rls_dynamic_plan_summary',
    'Dynamic mapping via reporting.v_rls_identity and current_username()',
    'Base',
    'procurement_rls',
    'EXISTS (SELECT 1 FROM reporting.v_rls_identity m WHERE m.superset_username = ''{{ (current_username() or "") | replace("''", "''''") }}'' AND (m.role_scope = ''admin'' OR (m.role_scope = ''analyst'' AND m.django_user_id = plan_owner_id)))'
  ),
  (
    'rls_dynamic_alerts',
    'Dynamic mapping via reporting.v_rls_identity and current_username()',
    'Base',
    'procurement_rls',
    'EXISTS (SELECT 1 FROM reporting.v_rls_identity m WHERE m.superset_username = ''{{ (current_username() or "") | replace("''", "''''") }}'' AND (m.role_scope = ''admin'' OR (m.role_scope = ''analyst'' AND (m.django_user_id = plan_owner_id OR m.django_user_id = assignee_id))))'
  );

INSERT INTO rls_filter_tables (rls_filter_id, table_id)
SELECT f.id, t.id
FROM row_level_security_filters f
JOIN tables t ON (
    (f.name = 'rls_dynamic_plan_summary' AND t.table_name = 'v_procurement_plan_summary')
    OR (f.name = 'rls_dynamic_alerts' AND t.table_name = 'v_procurement_alerts')
)
WHERE f.group_key = 'procurement_rls';

UPDATE tables
SET cache_timeout = -1
WHERE table_name IN ('v_procurement_plan_summary', 'v_procurement_alerts');

COMMIT;
