-- Creates the restricted user that will run every AI-generated query.
-- Safe to run again. Run it again after schema.sql, because recreating
-- the tables removes their permissions.

BEGIN;

-- Create the user only if it does not exist yet.
SELECT 'CREATE ROLE ayd_readonly'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ayd_readonly')
\gexec

-- The password comes from .env and is never written in this file.
-- New roles cannot create databases or roles and are never superusers, so there
-- is no need to say so. (Hosted databases reject NOSUPERUSER from normal users.)
ALTER ROLE ayd_readonly WITH LOGIN PASSWORD :'readonly_password';

-- Extra safety defaults: read-only transactions and a 5-second limit per query.
ALTER ROLE ayd_readonly SET default_transaction_read_only = on;
ALTER ROLE ayd_readonly SET statement_timeout = '5s';

-- Remove the default access that every user gets, then allow only what is needed.
REVOKE ALL ON DATABASE :"DBNAME" FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE :"DBNAME" TO ayd_readonly;
GRANT USAGE ON SCHEMA public TO ayd_readonly;

-- Start from nothing, so that permissions removed from this file really go away.
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM ayd_readonly;

-- Tables are listed one by one, so a table added later stays private by default.
GRANT SELECT ON categories, products, orders, order_items, payments TO ayd_readonly;

-- customers.email is personal data and is not needed for analytics, so it is left out.
GRANT SELECT (id, full_name, city, signup_date) ON customers TO ayd_readonly;

COMMIT;
