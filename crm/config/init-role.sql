\set ON_ERROR_STOP on
\getenv app_password APP_DATABASE_PASSWORD
SELECT format('CREATE ROLE catco_app LOGIN PASSWORD %L', :'app_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='catco_app') \gexec
GRANT CONNECT ON DATABASE catco TO catco_app;
GRANT USAGE, CREATE ON SCHEMA public TO catco_app;
-- Transfer tables created by earlier versions of this dedicated CATCO database.
SELECT format('ALTER TABLE public.%I OWNER TO catco_app', tablename)
FROM pg_tables WHERE schemaname='public' AND tableowner='catco'
AND (tablename LIKE 'sales\_%' OR tablename LIKE 'django\_%' OR tablename LIKE 'auth\_%') \gexec
