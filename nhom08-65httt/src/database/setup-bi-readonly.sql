-- CF-003D.2: Cấp vai trò PostgreSQL chỉ đọc tối thiểu cho Superset trên schema reporting.
-- Yêu cầu chạy với psql -v bi_user=... -v bi_pass=... -v app_db=... sau khi đã chạy reporting-views-bi.sql.

SELECT format('CREATE ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD %L', :'bi_user', :'bi_pass')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'bi_user') \gexec

SELECT format('ALTER ROLE %I WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT PASSWORD %L', :'bi_user', :'bi_pass') \gexec

SELECT format('GRANT CONNECT ON DATABASE %I TO %I', :'app_db', :'bi_user') \gexec

SELECT format('REVOKE CREATE ON SCHEMA public FROM PUBLIC') \gexec
SELECT format('REVOKE ALL ON SCHEMA public FROM %I', :'bi_user') \gexec
SELECT format('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM %I', :'bi_user') \gexec
SELECT format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM %I', :'bi_user') \gexec

SELECT format('REVOKE ALL ON SCHEMA reporting FROM PUBLIC') \gexec
SELECT format('GRANT USAGE ON SCHEMA reporting TO %I', :'bi_user') \gexec
SELECT format('REVOKE ALL ON ALL TABLES IN SCHEMA reporting FROM %I', :'bi_user') \gexec

SELECT format('GRANT SELECT ON TABLE reporting.%I TO %I', view_name, :'bi_user')
FROM unnest(ARRAY[
    'v_current_prices',
    'v_latest_exchange_rates',
    'v_latest_collection_runs',
    'v_ico_robustas_kpi',
    'v_current_price_summary',
    'v_news_quality_by_source',
    'v_news_topics',
    'v_collection_history'
]) AS view_name \gexec
