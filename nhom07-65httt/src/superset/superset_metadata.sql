SELECT format(
    'CREATE ROLE superset_meta LOGIN PASSWORD %L',
    :'superset_metadata_password'
)
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'superset_meta')
\gexec

ALTER ROLE superset_meta
    LOGIN PASSWORD :'superset_metadata_password'
    CONNECTION LIMIT 5;
ALTER ROLE superset_meta NOINHERIT;
ALTER ROLE superset_meta SET search_path = superset_meta;

SELECT format('REVOKE %I FROM superset_meta', granted_role.rolname)
  FROM pg_auth_members AS membership
  JOIN pg_roles AS member_role ON member_role.oid = membership.member
  JOIN pg_roles AS granted_role ON granted_role.oid = membership.roleid
 WHERE member_role.rolname = 'superset_meta';
\gexec

GRANT CONNECT ON DATABASE :"database_name" TO superset_meta;
GRANT CREATE ON DATABASE :"database_name" TO superset_meta;
CREATE SCHEMA IF NOT EXISTS superset_meta AUTHORIZATION :"db_owner";
REVOKE ALL ON SCHEMA superset_meta FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA superset_meta TO superset_meta;
REVOKE CREATE ON DATABASE :"database_name" FROM superset_meta;

SELECT (
    role.rolcanlogin
    AND NOT role.rolsuper
    AND NOT role.rolcreatedb
    AND NOT role.rolcreaterole
    AND NOT role.rolinherit
    AND NOT role.rolbypassrls
    AND role.rolconfig @> ARRAY['search_path=superset_meta']
    AND NOT EXISTS (
        SELECT 1 FROM pg_auth_members AS membership
        WHERE membership.member = role.oid
    )
    AND has_database_privilege('superset_meta', current_database(), 'CONNECT')
    AND has_schema_privilege('superset_meta', 'superset_meta', 'USAGE')
    AND has_schema_privilege('superset_meta', 'superset_meta', 'CREATE')
    AND NOT has_schema_privilege('superset_meta', 'public', 'CREATE')
    AND NOT has_schema_privilege('superset_meta', 'analytics', 'USAGE')
    AND NOT EXISTS (
        SELECT 1
          FROM pg_class AS relation
          JOIN pg_namespace AS namespace ON namespace.oid = relation.relnamespace
         WHERE relation.relkind IN ('r', 'p', 'v', 'm', 'f')
           AND namespace.nspname NOT IN ('pg_catalog', 'information_schema', 'superset_meta')
           AND (
               has_table_privilege('superset_meta', relation.oid, 'SELECT')
               OR has_table_privilege('superset_meta', relation.oid, 'INSERT')
               OR has_table_privilege('superset_meta', relation.oid, 'UPDATE')
               OR has_table_privilege('superset_meta', relation.oid, 'DELETE')
               OR has_table_privilege('superset_meta', relation.oid, 'TRUNCATE')
               OR has_table_privilege('superset_meta', relation.oid, 'REFERENCES')
               OR has_table_privilege('superset_meta', relation.oid, 'TRIGGER')
           )
    )
) AS superset_metadata_permissions_ok
FROM pg_roles AS role
WHERE role.rolname = 'superset_meta';
