\set ON_ERROR_STOP on
\getenv automation_password N8N_DB_PASSWORD
SELECT format('CREATE ROLE catco_automation LOGIN PASSWORD %L', :'automation_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='catco_automation') \gexec
SELECT 'CREATE DATABASE catco_automation OWNER catco_automation'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname='catco_automation') \gexec
