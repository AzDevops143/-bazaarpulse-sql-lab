-- =====================================================================
-- BazaarPulse Support Lab - Phase 3: Indexes, SARGability & EXPLAIN
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+
-- NOTE: Non-destructive study script. Run EXPLAIN / EXPLAIN ANALYZE in
--       MySQL Workbench against bazaarpulse_lab.
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- 1. Recommended Composite & Covering Indexes (run once if testing)
-- ---------------------------------------------------------------------
-- Existing in 01_schema.sql:
--   idx_orders_status          (order_status)
--   idx_tickets_status_created (ticket_status, created_at DESC)
--
-- New Phase 3 tuning indexes:
CREATE INDEX idx_orders_date_amt
    ON shop_orders (order_date, order_amount_inr);

CREATE INDEX idx_cust_city_signup
    ON customers (city, signup_date);

CREATE INDEX idx_tkt_status_created_id
    ON helpdesk_tickets (ticket_status, created_at DESC, ticket_id DESC);

-- ---------------------------------------------------------------------
-- 2. Non-SARGable vs SARGable Rewrites
--    Wrapping an indexed column in a function or leading wildcard
--    disables B-Tree range seeks and forces a full scan.
-- ---------------------------------------------------------------------

-- [BAD] Function on indexed column: order_date
EXPLAIN
SELECT COUNT(*) AS orders_2026, ROUND(SUM(order_amount_inr), 2) AS revenue_inr
FROM shop_orders
WHERE YEAR(order_date) = 2026;

-- [GOOD] SARGable half-open range seek (covering idx_orders_date_amt!)
EXPLAIN
SELECT COUNT(*) AS orders_2026, ROUND(SUM(order_amount_inr), 2) AS revenue_inr
FROM shop_orders
WHERE order_date >= '2026-01-01'
  AND order_date <  '2027-01-01';

-- [BAD] Function on UNIQUE column: email_id (prevents unique lookup)
EXPLAIN
SELECT customer_id, full_name, city
FROM customers
WHERE LOWER(email_id) = 'kishore.lobo.0001@bazaarmail.in';

-- [GOOD] Direct equality on UNIQUE utf8mb4_unicode_ci index (const lookup)
EXPLAIN
SELECT customer_id, full_name, city
FROM customers
WHERE email_id = 'kishore.lobo.0001@bazaarmail.in';

-- [BAD] Leading wildcard on text column: customer_message
EXPLAIN
SELECT ticket_id, created_at, customer_message
FROM helpdesk_tickets
WHERE customer_message LIKE '%UPI%';

-- [GOOD] Prefix / selective pre-filter (or FULLTEXT index in production)
-- Fulltext example (optional):
--   ALTER TABLE helpdesk_tickets ADD FULLTEXT INDEX ft_tkt_msg (customer_message);
--   SELECT ticket_id, created_at FROM helpdesk_tickets
--   WHERE MATCH(customer_message) AGAINST ('UPI' IN BOOLEAN MODE);
EXPLAIN
SELECT ticket_id, created_at, customer_message
FROM helpdesk_tickets
WHERE ticket_status = 'OPEN'
  AND customer_message LIKE '%UPI%';

-- ---------------------------------------------------------------------
-- 3. Composite Index Leftmost Prefix Rule: idx_cust_city_signup
--    Index column order: (city, signup_date)
-- ---------------------------------------------------------------------

-- [USES INDEX] Both leading column (city) and range column (signup_date)
EXPLAIN
SELECT customer_id, full_name, city, signup_date
FROM customers
WHERE city = 'Bengaluru'
  AND signup_date >= '2025-01-01';

-- [USES INDEX] Leading column (city) alone
EXPLAIN
SELECT customer_id, full_name
FROM customers
WHERE city = 'Bengaluru';

-- [SKIPS INDEX] Missing leftmost column (city) -> full table scan!
EXPLAIN
SELECT customer_id, full_name, city, signup_date
FROM customers
WHERE signup_date >= '2025-01-01';

-- ---------------------------------------------------------------------
-- 4. Covering Index ("Using index"): idx_tkt_status_created_id
--    Satisfies WHERE + ORDER BY + SELECT with zero table-row lookups!
-- ---------------------------------------------------------------------
EXPLAIN ANALYZE
SELECT ticket_id, created_at
FROM helpdesk_tickets
WHERE ticket_status = 'OPEN'
ORDER BY created_at DESC, ticket_id DESC
LIMIT 10;

-- ---------------------------------------------------------------------
-- 5. OFFSET vs Keyset (Cursor) Pagination on OPEN Queue (Page 3)
-- ---------------------------------------------------------------------
-- [SLOW AT SCALE] OFFSET scans & discards the first 20 (or 200,000!) rows
EXPLAIN
SELECT ticket_id, created_at
FROM helpdesk_tickets
WHERE ticket_status = 'OPEN'
ORDER BY created_at DESC, ticket_id DESC
LIMIT 10 OFFSET 20;

-- [FAST O(log N)] Keyset seek anchored on row 20:
-- ('2026-12-20 03:36:00', 'TKT-003541')
EXPLAIN
SELECT ticket_id, created_at
FROM helpdesk_tickets
WHERE ticket_status = 'OPEN'
  AND (
      created_at < '2026-12-20 03:36:00'
      OR (created_at = '2026-12-20 03:36:00' AND ticket_id < 'TKT-003541')
  )
ORDER BY created_at DESC, ticket_id DESC
LIMIT 10;
