-- =====================================================================
-- BazaarPulse Support Lab - Phase 4: Staff & Principal War Rooms
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+ (InnoDB)
-- Three architecture-level War Rooms (SD1-SD3) for 6-10 yr FDE/Staff roles.
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- STAFF WAR ROOM SD1: Read-Replica Checkout 404 (Causal Consistency)
-- Incident:
--   A shopper completes checkout on Primary DB (shop_orders INSERT),
--   gets redirected 80ms later to /orders/ORD-003254 served by a Read
--   Replica lagging 300ms behind -> HTTP 404 "Order Not Found"!
--
-- Fix Pattern (Read-Your-Own-Writes + GTID Wait):
--   1. Record Primary GTID after checkout commit:
--        SELECT @@GLOBAL.gtid_executed;
--   2. Option A (Fastest / Recommended): Pin session to Primary for
--      2-5 seconds after any write (sticky primary routing via middleware).
--   3. Option B (Replica GTID barrier before serving read):
--        SELECT WAIT_FOR_EXECUTED_GTID_SET('<primary_gtid_after_write>', 1);
--      Return value: 0 = replica caught up, 1 = timeout -> fallback to Primary!
--   4. Option C (Critical monetary reads): Always route checkout receipts,
--      refund balances, and idempotency checks straight to Primary.
-- ---------------------------------------------------------------------
-- Diagnostic checks on replica:
-- SHOW REPLICA STATUS\G   -- Check Seconds_Behind_Source & Executed_Gtid_Set
SELECT
    order_id,
    customer_id,
    order_status,
    payment_status,
    order_amount_inr
FROM shop_orders
WHERE order_id = 'ORD-003254';


-- ---------------------------------------------------------------------
-- STAFF WAR ROOM SD2: Zero-Downtime 10-Crore-Row Column Migration
-- Incident:
--   Backfilling a new column across 10 crore rows in one UPDATE blows
--   InnoDB undo logs, pegs CPU, and triggers replica lag > 10 minutes.
--
-- Pattern: Chunked 1,000-row PK Backfill Plan (6 chunks for 6,000 orders)
-- ---------------------------------------------------------------------
WITH numbered_orders AS (
    SELECT
        order_id,
        order_amount_inr,
        FLOOR((ROW_NUMBER() OVER (ORDER BY order_id ASC) - 1) / 1000) + 1 AS chunk_no
    FROM shop_orders
)
SELECT
    chunk_no,
    COUNT(*)                         AS rows_in_chunk,
    MIN(order_id)                    AS start_order_id,
    MAX(order_id)                    AS end_order_id,
    ROUND(SUM(order_amount_inr), 2)  AS chunk_inr
FROM numbered_orders
GROUP BY chunk_no
ORDER BY chunk_no ASC;

-- Production worker loop executes each chunk inside its own short TX:
--   UPDATE shop_orders
--   SET migration_flag = 1
--   WHERE order_id >= @start_id AND order_id <= @end_id;
--   COMMIT;
--   -- Throttle while replica Seconds_Behind_Source > 1s!


-- ---------------------------------------------------------------------
-- STAFF WAR ROOM SD3: Star Schema + Idempotent Daily Warehouse MERGE
-- Incident:
--   Airflow retried the nightly OLAP ETL after a transient network drop
--   and accidentally doubled every order in the executive dashboard!
--
-- Fix: Use primary-keyed fact_orders + INSERT ... ON DUPLICATE KEY UPDATE
--      (see phase4/02_star_schema_olap_merge.sql). Run twice -> identical
--      6,000 rows, 1,850 active customers, 10 cities, Rs 18,118,148.00!
-- ---------------------------------------------------------------------
SELECT
    c.city,
    COUNT(f.order_id)                 AS fact_orders,
    COUNT(DISTINCT f.customer_id)     AS active_customers,
    ROUND(SUM(f.order_amount_inr), 2) AS total_inr
FROM fact_orders f
INNER JOIN dim_customers c ON f.customer_id = c.customer_id
GROUP BY c.city
ORDER BY total_inr DESC, c.city ASC;
