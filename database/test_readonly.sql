-- Attacks the database as ayd_readonly. The first query must work;
-- every query after it must fail.
\set ON_ERROR_STOP off

\echo '1. SELECT (should work)'
SELECT current_user, COUNT(*) AS orders FROM orders;

-- A user can switch this default off, so it is not our real protection.
-- We switch it off here to prove that the permissions block the attacks.
SET default_transaction_read_only = off;

\echo '2. DELETE (should fail)'
DELETE FROM customers;

\echo '3. UPDATE (should fail)'
UPDATE products SET price = 1;

\echo '4. INSERT (should fail)'
INSERT INTO categories (name) VALUES ('Hacked');

\echo '5. DROP TABLE (should fail)'
DROP TABLE orders;

\echo '6. CREATE TABLE (should fail)'
CREATE TABLE hacked (id INTEGER);

\echo '7. Slow query (should be stopped after 5 seconds)'
SELECT pg_sleep(20);
