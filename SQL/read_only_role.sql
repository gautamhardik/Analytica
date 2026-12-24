-- A login for the public API that can read and nothing else. Run once, as the database owner:
--   psql "$DATABASE_URL" -v password="..." -f SQL/read_only_role.sql
-- The derived tables are dropped and recreated on a rebuild, so future tables are covered too.
CREATE ROLE analytica_reader LOGIN PASSWORD :'password';
GRANT USAGE ON SCHEMA public TO analytica_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO analytica_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO analytica_reader;
ALTER ROLE analytica_reader SET default_transaction_read_only = on;
ALTER ROLE analytica_reader SET statement_timeout = '15s';
ALTER ROLE analytica_reader SET jit = off;
