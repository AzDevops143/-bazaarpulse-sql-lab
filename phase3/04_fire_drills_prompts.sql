-- =====================================================================
-- BazaarPulse Support Lab - Phase 3: Production Fire Drills (Prompts)
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+
-- Compare your answers with phase3/05_fire_drills_solutions.sql after
-- attempting each drill! Staff Stretch Drills P1-P3 have no SQL spoilers.
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- FIRE DRILL 1 (P0): "11 AM Festive Sale Dashboard Timed Out!"
-- PagerDuty Alert:
--   Finance reports the 2026 YTD dashboard query does a full table scan
--   on shop_orders:
--     SELECT COUNT(*), SUM(order_amount_inr) FROM shop_orders
--     WHERE YEAR(order_date) = 2026;
--   Rewrite it to be SARGable, design a covering index so MySQL reads
--   zero data pages, and verify identical totals (2,451 orders).
-- Hint:
--   Use a half-open range (>= '2026-01-01' AND < '2027-01-01').
-- ---------------------------------------------------------------------
-- Write your index + rewritten query below:



-- ---------------------------------------------------------------------
-- FIRE DRILL 2 (P0): "Customer Got Refunded Twice on Retry Webhook!"
-- PagerDuty Alert:
--   Two concurrent Razorpay retry callbacks hit /refunds within 30ms
--   for the same order and issued double payouts. Design the schema
--   guard and atomic transaction preventing double refunds even under
--   heavy concurrency.
-- Hint:
--   Combine UNIQUE (order_id, idempotency_key) with SELECT ... FOR UPDATE
--   inside START TRANSACTION ... COMMIT.
-- ---------------------------------------------------------------------
-- Write your DDL + transaction outline below:



-- ---------------------------------------------------------------------
-- FIRE DRILL 3 (P1): "Zero-Ticket Days Vanished + Cohort Retention"
-- PagerDuty Alert:
--   Part A: Generate a continuous 21-day calendar spine from 2026-12-01
--           through 2026-12-21 using WITH RECURSIVE and show daily ticket
--           counts (including 0-ticket days!).
--   Part B: Build a Month-0 through Month-3 customer retention cohort
--           matrix for first-order cohorts 2024-01 through 2024-06.
-- Hint:
--   LEFT JOIN helpdesk_tickets onto the recursive calendar spine using a
--   half-open daily range (do NOT put ticket filters in WHERE!).
-- ---------------------------------------------------------------------
-- Write your queries below:



-- ---------------------------------------------------------------------
-- FIRE DRILL 4 (P1): "Reconcile Messy Razorpay/UPI JSON Webhooks"
-- PagerDuty Alert:
--   Incoming gateway payloads land in a payment_webhooks(raw_payload JSON)
--   table. Create a MySQL 8 schema with a STORED/VIRTUAL generated column
--   + index on $.order_id, then reconcile webhook paid amount (paise ->
--   INR!) against shop_orders.order_amount_inr to spot mismatches!
-- Hint:
--   Use raw_payload->>'$.order_id' and divide paise by 100.0.
-- ---------------------------------------------------------------------
-- Write your DDL + reconciliation query below:



-- ---------------------------------------------------------------------
-- FIRE DRILL 5 (P1): "10-Crore-Row Queue Pagination Meltdown"
-- PagerDuty Alert:
--   Support portal page 3 (LIMIT 10 OFFSET 20) stalls at huge offsets.
--   Rewrite page 3 of OPEN tickets using Keyset (Cursor) Pagination
--   anchored on row 20 ('2026-12-20 03:36:00', 'TKT-003541') and propose
--   a RANGE partitioning plan for a 10-crore-row archive table.
-- Hint:
--   Tie-break created_at with ticket_id using OR (or row-value tuple).
-- ---------------------------------------------------------------------
-- Write your keyset query + partitioning DDL comment below:



-- ---------------------------------------------------------------------
-- FIRE DRILL 6 (P1): "VIP Tier Upgrade Rewrote Last Year's Report!"
-- PagerDuty Alert:
--   Finance noticed ORD-003254 (placed 2025-09-21 by CUST-00718) suddenly
--   jumped from Gold to Platinum revenue after CUST-00718 upgraded on
--   2025-10-01. Using customer_tier_history (SCD Type 2, see
--   phase3/06_scd2_outbox_views.sql), write a point-in-time join showing
--   both the wrong current tier and the exact tier held at checkout for
--   CUST-00718 and CUST-01893.
-- Hint:
--   Use half-open interval logic:
--   o.order_date >= h.valid_from AND (h.valid_to IS NULL OR o.order_date < h.valid_to).
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- FIRE DRILL 7 (P0): "Bulk Ticket Cleanup Locked the Whole Support App!"
-- PagerDuty Alert:
--   An analyst ran a single UPDATE helpdesk_tickets SET ticket_status =
--   'CLOSED' WHERE created_at < '2024-06-01' without a PK limit — holding
--   InnoDB next-key/gap locks for 14 seconds and stalling live agents.
--   Design a safe chunked PK batch UPDATE pattern (500 rows per batch).
-- Hint:
--   Walk forward using ticket_id PK ranges in short committed batches
--   (e.g., WHERE ticket_id > last_id ORDER BY ticket_id LIMIT 500).
-- ---------------------------------------------------------------------
-- Write your chunked update pattern / pseudocode comment below:



-- ---------------------------------------------------------------------
-- FIRE DRILL 8 (P1): "Correlated Subquery Timeout on Big-Ticket Audit"
-- PagerDuty Alert:
--   Fraud ops wants every order strictly above its OWN customer's average
--   order amount (order_amount_inr > customer_avg_inr). The legacy query
--   uses a correlated subquery executing once per row. Rewrite it as a
--   single-pass window query (AVG() OVER (PARTITION BY customer_id)) and
--   report exact qualifying order count + total INR!
-- Hint:
--   Compute customer_avg_inr inside a CTE, then filter outside.
-- ---------------------------------------------------------------------
-- Write your query below:



-- =====================================================================
-- STAFF STRETCH DRILLS (P1-P3) — Unsolved Homework (Checksums Only)
-- =====================================================================

-- ---------------------------------------------------------------------
-- STRETCH P1: Year-over-Year Retained Customers (SARGable)
-- Prompt:
--   Count distinct customers who placed >= 1 order in calendar year 2025
--   AND >= 1 order in calendar year 2026 WITHOUT using YEAR(order_date).
-- Hint:
--   Filter order_date with >= '2025-01-01' AND < '2027-01-01', then
--   GROUP BY customer_id with conditional HAVING checks.
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- STRETCH P2: Same-Day Repeat Checkout Audit
-- Prompt:
--   Find all (customer_id, order_date) pairs where the same customer
--   placed more than 1 order on the exact same date. Report: pair_count,
--   total_orders, and total_inr across those repeat checkouts.
-- Hint:
--   GROUP BY customer_id, order_date HAVING COUNT(*) > 1 inside a CTE.
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- STRETCH P3: Silent-Day Audit (December 2026)
-- Prompt:
--   Using WITH RECURSIVE over '2026-12-01'..'2026-12-21', return ONLY
--   the calendar dates with ZERO helpdesk tickets created.
-- Hint:
--   Filter HAVING COUNT(t.ticket_id) = 0 after LEFT JOINing tickets.
-- ---------------------------------------------------------------------
-- Write your query below:
