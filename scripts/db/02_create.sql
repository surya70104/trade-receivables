-- OAK Audit Trade Receivables: create two roles and two databases. Run once, as a superuser.
--
-- It STOPS WITHOUT CHANGING ANYTHING if you are not a superuser, the server is older than
-- PostgreSQL 13, or any of these names already exists (ignoring upper and lower case):
--   roles      oak_receivables_owner, oak_receivables_app
--   databases  oak_receivables, oak_receivables_test
-- It never drops anything and never touches any other database or role.
--
-- PostgreSQL cannot create a database inside a transaction, so it works in stages and fails
-- closed: each database is created closed to connections and opens only together with its
-- restricted rights, and the roles may log in only at the last stage. If it stops part-way,
-- run 01_check_names.sql to see what exists; nothing is dropped automatically.
--
--   oak_receivables_owner  changes table structure (migrations)
--   oak_receivables_app    used by the running app; cannot change table structure
--
-- No password is set here. Set them afterwards with the commands the script prints.
-- Do not run it with psql -1 / --single-transaction.
--
-- Run from the module folder (psql asks for the password itself):
--   & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -h localhost -p 5432 -U postgres -d postgres -f scripts\db\02_create.sql

\set ON_ERROR_STOP on

SELECT coalesce((SELECT rolsuper FROM pg_catalog.pg_roles WHERE rolname = current_user), false)
           AS is_superuser,
       current_setting('server_version_num')::int >= 130000 AS version_ok,
       (SELECT count(*) FROM pg_catalog.pg_roles
         WHERE lower(rolname) IN ('oak_receivables_owner', 'oak_receivables_app'))
     + (SELECT count(*) FROM pg_catalog.pg_database
         WHERE lower(datname) IN ('oak_receivables', 'oak_receivables_test')) = 0 AS names_free
\gset

\if :is_superuser
\else
    \echo 'STOPPED: connect as a PostgreSQL superuser (for example postgres). Nothing was changed.'
    \quit
\endif
\if :version_ok
\else
    \echo 'STOPPED: PostgreSQL 13 or later is required. Nothing was changed.'
    \quit
\endif
\if :names_free
\else
    \echo 'STOPPED: one of the Trade Receivables role or database names already exists.'
    \echo 'Run scripts\\db\\01_check_names.sql to see which. Nothing was changed.'
    \quit
\endif

\echo 'Stage 1: roles, unable to log in until the last stage'
BEGIN;
CREATE ROLE oak_receivables_owner NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT;
CREATE ROLE oak_receivables_app   NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT;
COMMENT ON ROLE oak_receivables_owner IS 'OAK Trade Receivables: runs migrations. Created by scripts/db/02_create.sql.';
COMMENT ON ROLE oak_receivables_app   IS 'OAK Trade Receivables: the app, limited rights. Created by scripts/db/02_create.sql.';
COMMIT;

\echo 'Stage 2: database oak_receivables, closed to connections'
CREATE DATABASE oak_receivables ENCODING 'UTF8' TEMPLATE template0 ALLOW_CONNECTIONS false;

\echo 'Stage 3: rights on oak_receivables, then open it'
BEGIN;
COMMENT ON DATABASE oak_receivables IS 'OAK Trade Receivables. Created by scripts/db/02_create.sql.';
REVOKE ALL ON DATABASE oak_receivables FROM PUBLIC;
GRANT CONNECT, CREATE ON DATABASE oak_receivables TO oak_receivables_owner;
GRANT CONNECT ON DATABASE oak_receivables TO oak_receivables_app;
ALTER ROLE oak_receivables_app IN DATABASE oak_receivables SET search_path = public;
ALTER DATABASE oak_receivables ALLOW_CONNECTIONS true;
COMMIT;

\echo 'Stage 4: database oak_receivables_test, closed to connections'
CREATE DATABASE oak_receivables_test ENCODING 'UTF8' TEMPLATE template0 ALLOW_CONNECTIONS false;

\echo 'Stage 5: rights on oak_receivables_test, then open it'
BEGIN;
COMMENT ON DATABASE oak_receivables_test IS 'OAK Trade Receivables: automated tests only. Created by scripts/db/02_create.sql.';
REVOKE ALL ON DATABASE oak_receivables_test FROM PUBLIC;
GRANT CONNECT, CREATE ON DATABASE oak_receivables_test TO oak_receivables_owner;
GRANT CONNECT ON DATABASE oak_receivables_test TO oak_receivables_app;
ALTER ROLE oak_receivables_app IN DATABASE oak_receivables_test SET search_path = public;
ALTER DATABASE oak_receivables_test ALLOW_CONNECTIONS true;
COMMIT;

\echo 'Stage 6: the public schema inside each database'
\connect oak_receivables
BEGIN;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO oak_receivables_owner;
GRANT USAGE ON SCHEMA public TO oak_receivables_app;
COMMIT;
\connect oak_receivables_test
BEGIN;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO oak_receivables_owner;
GRANT USAGE ON SCHEMA public TO oak_receivables_app;
COMMIT;
\connect postgres

\echo 'Stage 7: the roles may log in (they have no passwords yet)'
BEGIN;
ALTER ROLE oak_receivables_owner LOGIN;
ALTER ROLE oak_receivables_app LOGIN;
COMMIT;

\echo 'Done. Now set a password for each role (see README, Database setup).'
