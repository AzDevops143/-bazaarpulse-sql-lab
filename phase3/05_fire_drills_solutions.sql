-- =====================================================================
-- BazaarPulse Support Lab - Phase 3: Fire Drill Solutions (MySQL 8)
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+
-- Verified solutions for Fire Drills FD1-FD5 + Stretch Drills P1-P3.
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- FIRE DRILL 1: SARGable 2026 YTD Revenue + Covering Index
-- ---------------------------------------------------------------------
-- Covering index (from phase3/01_indexes_explain.sql):
--   CREATE INDEX idx_orders_date_amt ON shop_orders (order_date, order_amount_inr);
SELECT
    COUNT(*)                         AS orders_2026,
    ROUND(SUM(order_amount_inr), 2)  AS revenue_2026_inr
FROM shop_orders
WHERE order_date >= '2026-01-01'
  AND order_date <  '2027-01-01';


-- ---------------------------------------------------------------------
-- FIRE DRILL 2: Concurrent Double-Refund Guard (See 03_transactions_locking.sql)
-- ---------------------------------------------------------------------
-- See phase3/03_transactions_locking.sql for full refund_ledger DDL
-- (UNIQUE (order_id, idempotency_key)) + START TRANSACTION + FOR UPDATE
-- + sorted lock-ordering deadlock prevention.


-- ---------------------------------------------------------------------
-- FIRE DRILL 3 (Part A): WITH RECURSIVE 21-Day Zero-Gap Ticket Calendar
-- ---------------------------------------------------------------------
WITH RECURSIVE cal (dt) AS (
    SELECT DATE('2026-12-01')
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM cal
    WHERE dt < '2026-12-21'
)
SELECT
    c.dt                  AS ticket_date,
    COUNT(t.ticket_id)    AS ticket_cnt
FROM cal c
LEFT JOIN helpdesk_tickets t
  ON t.created_at >= CONCAT(c.dt, ' 00:00:00')
 AND t.created_at <  CONCAT(DATE_ADD(c.dt, INTERVAL 1 DAY), ' 00:00:00')
GROUP BY c.dt
ORDER BY c.dt ASC;


-- ---------------------------------------------------------------------
-- FIRE DRILL 3 (Part B): Month-0 to Month-3 Customer Cohort Retention
-- ---------------------------------------------------------------------
WITH first_ord AS (
    SELECT
        customer_id,
        DATE_FORMAT(MIN(order_date), '%Y-%m') AS cohort_ym,
        MIN(DATE_FORMAT(order_date, '%Y-%m-01')) AS cohort_month_start
    FROM shop_orders
    GROUP BY customer_id
),
ord_offsets AS (
    SELECT
        f.cohort_ym,
        o.customer_id,
        TIMESTAMPDIFF(MONTH, f.cohort_month_start, DATE_FORMAT(o.order_date, '%Y-%m-01')) AS m_offset
    FROM first_ord f
    INNER JOIN shop_orders o ON f.customer_id = o.customer_id
    WHERE f.cohort_ym BETWEEN '2024-01' AND '2024-06'
)
SELECT
    cohort_ym,
    COUNT(DISTINCT CASE WHEN m_offset = 0 THEN customer_id END) AS m0_customers,
    COUNT(DISTINCT CASE WHEN m_offset = 1 THEN customer_id END) AS m1_customers,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN m_offset = 1 THEN customer_id END)
          / COUNT(DISTINCT CASE WHEN m_offset = 0 THEN customer_id END), 1) AS m1_pct,
    COUNT(DISTINCT CASE WHEN m_offset = 2 THEN customer_id END) AS m2_customers,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN m_offset = 2 THEN customer_id END)
          / COUNT(DISTINCT CASE WHEN m_offset = 0 THEN customer_id END), 1) AS m2_pct,
    COUNT(DISTINCT CASE WHEN m_offset = 3 THEN customer_id END) AS m3_customers,
    ROUND(100.0 * COUNT(DISTINCT CASE WHEN m_offset = 3 THEN customer_id END)
          / COUNT(DISTINCT CASE WHEN m_offset = 0 THEN customer_id END), 1) AS m3_pct
FROM ord_offsets
GROUP BY cohort_ym
ORDER BY cohort_ym ASC;


-- ---------------------------------------------------------------------
-- FIRE DRILL 4: Razorpay/UPI JSON Webhooks + Generated Column Index
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS payment_webhooks (
    webhook_id    BIGINT       NOT NULL AUTO_INCREMENT,
    received_at   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    raw_payload   JSON         NOT NULL,
    order_id      VARCHAR(12)  GENERATED ALWAYS AS (raw_payload->>'$.order_id') STORED,
    gateway_event VARCHAR(40)  GENERATED ALWAYS AS (raw_payload->>'$.event') VIRTUAL,
    PRIMARY KEY (webhook_id),
    KEY idx_webhooks_order_id (order_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Reconcile captured webhook amount (paise / 100.0) against shop_orders
SELECT
    w.order_id,
    w.raw_payload->>'$.payment_id'             AS payment_id,
    w.raw_payload->>'$.method'                 AS method,
    w.raw_payload->>'$.status'                 AS webhook_status,
    ROUND(CAST(w.raw_payload->>'$.amount_paise' AS DECIMAL(12,2)) / 100.0, 2) AS webhook_inr,
    o.order_amount_inr                         AS order_inr,
    CASE
        WHEN o.order_id IS NULL THEN 'MISSING_ORDER'
        WHEN ABS((CAST(w.raw_payload->>'$.amount_paise' AS DECIMAL(12,2)) / 100.0)
                 - o.order_amount_inr) > 0.01 THEN 'AMOUNT_MISMATCH'
        WHEN (w.raw_payload->>'$.status') = 'failed' THEN 'FAILED_PAYMENT'
        ELSE 'MATCHED'
    END AS recon_status
FROM payment_webhooks w
LEFT JOIN shop_orders o ON w.order_id = o.order_id
ORDER BY w.webhook_id ASC;


-- ---------------------------------------------------------------------
-- FIRE DRILL 5: Keyset (Cursor) Pagination + RANGE Partitioning Design
-- ---------------------------------------------------------------------
-- Page 3 of OPEN tickets after row 20 ('2026-12-20 03:36:00', 'TKT-003541')
SELECT
    ticket_id,
    order_id,
    channel,
    priority,
    created_at
FROM helpdesk_tickets
WHERE ticket_status = 'OPEN'
  AND (
      created_at < '2026-12-20 03:36:00'
      OR (created_at = '2026-12-20 03:36:00' AND ticket_id < 'TKT-003541')
  )
ORDER BY created_at DESC, ticket_id DESC
LIMIT 10;

-- Partitioning blueprint for a 10-crore-row archive table (partition key MUST
-- be included in every PRIMARY/UNIQUE key in MySQL InnoDB!):
-- CREATE TABLE helpdesk_tickets_archive (
--     ticket_id      VARCHAR(12) NOT NULL,
--     order_id       VARCHAR(12) NOT NULL,
--     ticket_status  VARCHAR(20) NOT NULL,
--     created_at     DATETIME    NOT NULL,
--     PRIMARY KEY (ticket_id, created_at)
-- ) PARTITION BY RANGE (YEAR(created_at)) (
--     PARTITION p2024 VALUES LESS THAN (2025),
--     PARTITION p2025 VALUES LESS THAN (2026),
--     PARTITION p2026 VALUES LESS THAN (2027),
--     PARTITION pmax  VALUES LESS THAN MAXVALUE
-- );


-- ---------------------------------------------------------------------
-- FIRE DRILL 6: SCD Type 2 Point-in-Time Loyalty Tier Join
-- ---------------------------------------------------------------------
-- Prerequisite: execute phase3/06_scd2_outbox_views.sql
SELECT
    o.order_id,
    o.customer_id,
    o.order_date,
    o.order_amount_inr,
    c.loyalty_tier AS current_tier_snapshot,
    h.loyalty_tier AS tier_at_checkout_scd2
FROM shop_orders o
INNER JOIN customers c
    ON o.customer_id = c.customer_id
INNER JOIN customer_tier_history h
    ON o.customer_id = h.customer_id
   AND o.order_date >= h.valid_from
   AND (h.valid_to IS NULL OR o.order_date < h.valid_to)
WHERE o.customer_id IN ('CUST-00718', 'CUST-01893')
ORDER BY o.customer_id ASC, o.order_date ASC, o.order_id ASC;


-- ---------------------------------------------------------------------
-- FIRE DRILL 7: Chunked PK Batch Update (Avoiding Gap-Lock Contention)
-- ---------------------------------------------------------------------
-- [BAD] Locks huge date range + gap locks in a single long transaction:
--   UPDATE helpdesk_tickets
--   SET ticket_status = 'CLOSED'
--   WHERE ticket_status = 'RESOLVED' AND created_at < '2024-06-01';
--
-- [GOOD] Short committed batches ordered by PRIMARY KEY (500 rows/tx):
--   Loop in Python/app worker with last_id = '' until rows_affected = 0:
--   START TRANSACTION;
--   UPDATE helpdesk_tickets
--   SET ticket_status = 'CLOSED'
--   WHERE ticket_id IN (
--       SELECT ticket_id FROM (
--           SELECT ticket_id
--           FROM helpdesk_tickets
--           WHERE ticket_id > @last_id
--             AND ticket_status = 'RESOLVED'
--             AND created_at < '2024-06-01'
--           ORDER BY ticket_id ASC
--           LIMIT 500
--       ) batch
--   );
--   COMMIT;
--   -- Advance @last_id to MAX(ticket_id) from batch; sleep 50ms if needed.


-- ---------------------------------------------------------------------
-- FIRE DRILL 8: Correlated Subquery -> Single-Pass Window Rewrite
-- ---------------------------------------------------------------------
-- [LEGACY CORRELATED SUBQUERY] — Re-scans customer orders per row:
--   SELECT o.order_id, o.customer_id, o.order_amount_inr
--   FROM shop_orders o
--   WHERE o.order_amount_inr > (
--       SELECT AVG(o2.order_amount_inr)
--       FROM shop_orders o2
--       WHERE o2.customer_id = o.customer_id
--   );
--
-- [FAST SINGLE-PASS WINDOW REWRITE] (2,585 orders / Rs 12,135,178.00):
WITH order_with_cust_avg AS (
    SELECT
        order_id,
        customer_id,
        order_date,
        order_amount_inr,
        AVG(order_amount_inr) OVER (PARTITION BY customer_id) AS customer_avg_inr
    FROM shop_orders
)
SELECT
    COUNT(*)                         AS above_avg_order_count,
    ROUND(SUM(order_amount_inr), 2)  AS above_avg_total_inr
FROM order_with_cust_avg
WHERE order_amount_inr > customer_avg_inr;


-- =====================================================================
-- STAFF STRETCH DRILLS — Reference Solutions (P1-P3)
-- =====================================================================

-- STRETCH P1: Year-over-Year Retained Customers (2025 AND 2026, SARGable)
SELECT COUNT(*) AS retained_2025_2026_customers
FROM (
    SELECT customer_id
    FROM shop_orders
    WHERE order_date >= '2025-01-01'
      AND order_date <  '2027-01-01'
    GROUP BY customer_id
    HAVING SUM(CASE WHEN order_date < '2026-01-01' THEN 1 ELSE 0 END) > 0
       AND SUM(CASE WHEN order_date >= '2026-01-01' THEN 1 ELSE 0 END) > 0
) retained;

-- STRETCH P2: Same-Day Repeat Checkout Audit
WITH dup_pairs AS (
    SELECT
        customer_id,
        order_date,
        COUNT(*)                         AS orders_that_day,
        ROUND(SUM(order_amount_inr), 2)  AS day_inr
    FROM shop_orders
    GROUP BY customer_id, order_date
    HAVING COUNT(*) > 1
)
SELECT
    COUNT(*)                  AS pair_count,
    SUM(orders_that_day)      AS total_orders,
    ROUND(SUM(day_inr), 2)    AS total_inr
FROM dup_pairs;

-- STRETCH P3: Silent (Zero-Ticket) Dates in 2026-12-01..2026-12-21
WITH RECURSIVE cal (dt) AS (
    SELECT DATE('2026-12-01')
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM cal
    WHERE dt < '2026-12-21'
)
SELECT c.dt AS silent_date
FROM cal c
LEFT JOIN helpdesk_tickets t
  ON t.created_at >= CONCAT(c.dt, ' 00:00:00')
 AND t.created_at <  CONCAT(DATE_ADD(c.dt, INTERVAL 1 DAY), ' 00:00:00')
GROUP BY c.dt
HAVING COUNT(t.ticket_id) = 0
ORDER BY c.dt ASC;
