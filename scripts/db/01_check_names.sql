-- OAK Audit Trade Receivables: database pre-check. READ-ONLY.
--
-- Run it before 02_create.sql, and again if 02_create.sql ever stops part-way. It shows who you
-- are connected as, the server version, and whether each name this module would create already
-- exists. It creates, changes and deletes nothing: everything runs in a READ ONLY transaction
-- that is rolled back. It shows no passwords and looks for no other project's names.
--
-- Run from the module folder (psql asks for the password itself):
--   & "C:\Program Files\PostgreSQL\16\bin\psql.exe" -h localhost -p 5432 -U postgres -d postgres -f scripts\db\01_check_names.sql

\set ON_ERROR_STOP on
\echo 'Trade Receivables pre-check: read-only, nothing is created or changed.'

BEGIN READ ONLY;

SELECT current_user AS connected_as,
       (SELECT rolsuper FROM pg_catalog.pg_roles WHERE rolname = current_user) AS is_superuser,
       current_setting('server_version') AS server_version,
       current_setting('server_version_num')::int >= 130000 AS version_13_or_later;

\echo 'Names 02_create.sql would create (already_exists must be f for every row):'
SELECT proposed.name AS proposed_name,
       proposed.kind,
       CASE proposed.kind
           WHEN 'role' THEN EXISTS (
               SELECT 1 FROM pg_catalog.pg_roles r WHERE lower(r.rolname) = proposed.name)
           ELSE EXISTS (
               SELECT 1 FROM pg_catalog.pg_database d WHERE lower(d.datname) = proposed.name)
       END AS already_exists
  FROM (VALUES ('oak_receivables_owner', 'role'),
               ('oak_receivables_app', 'role'),
               ('oak_receivables', 'database'),
               ('oak_receivables_test', 'database')) AS proposed(name, kind)
 ORDER BY proposed.kind DESC, proposed.name;

ROLLBACK;
\echo 'Pre-check finished. Nothing was changed.'
