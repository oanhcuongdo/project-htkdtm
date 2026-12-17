SELECT format(
    'CREATE ROLE analytics_ro LOGIN PASSWORD %L',
    :'analytics_ro_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'analytics_ro')
\gexec

ALTER ROLE analytics_ro
    LOGIN PASSWORD :'analytics_ro_password'
    CONNECTION LIMIT 5;
-- Existing analytics_ro roles may have been created before the read-only
-- setup enforced NOINHERIT. Tighten the existing role without touching
-- provider-managed SUPERUSER/CREATEDB/CREATEROLE attributes.
ALTER ROLE analytics_ro NOINHERIT;
ALTER ROLE analytics_ro SET default_transaction_read_only = on;
ALTER ROLE analytics_ro SET search_path = analytics;

-- Remove any stale group memberships before granting the narrowly scoped role.
SELECT format('REVOKE %I FROM analytics_ro', granted_role.rolname)
  FROM pg_auth_members AS membership
  JOIN pg_roles AS member_role ON member_role.oid = membership.member
  JOIN pg_roles AS granted_role ON granted_role.oid = membership.roleid
 WHERE member_role.rolname = 'analytics_ro';
\gexec

GRANT CONNECT ON DATABASE :"database_name" TO analytics_ro;
REVOKE ALL ON SCHEMA analytics FROM analytics_ro;
REVOKE ALL ON SCHEMA public FROM analytics_ro;
GRANT USAGE ON SCHEMA analytics TO analytics_ro;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER
    ON ALL TABLES IN SCHEMA analytics FROM analytics_ro;
REVOKE ALL ON ALL TABLES IN SCHEMA analytics FROM analytics_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO analytics_ro;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM analytics_ro;
-- PostgreSQL 14 grants CREATE on public to PUBLIC by default. Keep application
-- owners working while preventing the BI login from creating objects there.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
ALTER DEFAULT PRIVILEGES FOR ROLE :"db_owner" IN SCHEMA analytics
    GRANT SELECT ON TABLES TO analytics_ro;

WITH role AS (
    SELECT * FROM pg_roles WHERE rolname = 'analytics_ro'
), audit AS (
    SELECT array_remove(ARRAY[
        CASE WHEN role.rolcanlogin THEN NULL ELSE 'LOGIN is disabled' END,
        CASE WHEN NOT role.rolsuper THEN NULL ELSE 'SUPERUSER is enabled' END,
        CASE WHEN NOT role.rolcreatedb THEN NULL ELSE 'CREATEDB is enabled' END,
        CASE WHEN NOT role.rolcreaterole THEN NULL ELSE 'CREATEROLE is enabled' END,
        CASE WHEN NOT role.rolinherit THEN NULL ELSE 'INHERIT is enabled' END,
        CASE WHEN NOT role.rolbypassrls THEN NULL ELSE 'BYPASSRLS is enabled' END,
        CASE WHEN role.rolconfig @> ARRAY['default_transaction_read_only=on']
             THEN NULL ELSE 'default_transaction_read_only is not on' END,
        CASE WHEN NOT EXISTS (
            SELECT 1 FROM pg_auth_members AS membership
            WHERE membership.member = role.oid
        ) THEN NULL ELSE 'role has inherited group memberships' END,
        CASE WHEN has_schema_privilege('analytics_ro', 'analytics', 'USAGE')
             THEN NULL ELSE 'missing USAGE on analytics schema' END,
        CASE WHEN NOT has_schema_privilege('analytics_ro', 'analytics', 'CREATE')
             THEN NULL ELSE 'CREATE is granted on analytics schema' END,
        CASE WHEN NOT has_schema_privilege('analytics_ro', 'public', 'CREATE')
             THEN NULL ELSE 'CREATE is granted on public schema' END,
        CASE WHEN has_table_privilege('analytics_ro', 'analytics.v_bi_d1_dataset_supply', 'SELECT')
             THEN NULL ELSE 'missing SELECT on required BI view' END,
        CASE WHEN NOT EXISTS (
            SELECT 1
              FROM pg_class AS relation
              JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
             WHERE relation.relkind IN ('r', 'p', 'v', 'm', 'f')
               AND namespace.nspname NOT IN ('pg_catalog', 'information_schema')
               AND (
                   (namespace.nspname <> 'analytics'
                       AND has_table_privilege('analytics_ro', relation.oid, 'SELECT'))
                   OR has_table_privilege('analytics_ro', relation.oid, 'INSERT')
                   OR has_table_privilege('analytics_ro', relation.oid, 'UPDATE')
                   OR has_table_privilege('analytics_ro', relation.oid, 'DELETE')
                   OR has_table_privilege('analytics_ro', relation.oid, 'TRUNCATE')
                   OR has_table_privilege('analytics_ro', relation.oid, 'REFERENCES')
                   OR has_table_privilege('analytics_ro', relation.oid, 'TRIGGER')
               )
        ) THEN NULL ELSE 'table privileges exceed read-only analytics scope' END
    ], NULL) AS failures
    FROM role
)
SELECT CASE
    WHEN cardinality(failures) = 0 THEN 't'
    ELSE 'failed checks: ' || array_to_string(failures, ', ')
END AS analytics_ro_permissions_ok
FROM audit;
