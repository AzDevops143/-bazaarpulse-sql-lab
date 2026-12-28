-- =====================================================================
-- BazaarPulse Support Lab - Phase 3: SCD Type 2, Views, Rollups & Outbox
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+ (InnoDB)
-- Demonstrates:
--   1. SCD Type 2 loyalty tier history (point-in-time attribution)
--   2. Production VIEW (v_clean_delivered_orders)
--   3. Pre-aggregated rollup table (daily_ops_summary)
--   4. Transactional Outbox CDC pattern (order_outbox)
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- 1. SCD Type 2: customer_tier_history
--    Preserves historical loyalty tiers using half-open [valid_from, valid_to)
--    intervals so past orders are attributed to the tier held AT CHECKOUT,
--    never overwritten by a later upgrade!
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customer_tier_history (
    history_id   BIGINT      NOT NULL AUTO_INCREMENT,
    customer_id  VARCHAR(12) NOT NULL,
    loyalty_tier ENUM('Standard', 'Silver', 'Gold', 'Platinum') NOT NULL,
    valid_from   DATE        NOT NULL,
    valid_to     DATE        NULL COMMENT 'Exclusive upper bound; NULL = current row',
    is_current   TINYINT(1)  NOT NULL DEFAULT 1,
    CONSTRAINT pk_cust_tier_hist PRIMARY KEY (history_id),
    CONSTRAINT fk_hist_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_hist_dates CHECK (valid_to IS NULL OR valid_to > valid_from),
    CONSTRAINT chk_hist_curr CHECK (is_current IN (0, 1)),
    KEY idx_hist_cust_dates (customer_id, valid_from, valid_to)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Sample deterministic history for CUST-00718 (ORD-003254 showcase)
-- and CUST-01893 (War Room 2 top VIP):
INSERT INTO customer_tier_history
    (customer_id, loyalty_tier, valid_from, valid_to, is_current)
VALUES
    -- CUST-00718 (Gurpreet Saxena): upgraded Gold -> Platinum on 2025-10-01
    -- NOTE: ORD-003254 (2025-09-21, Rs 6,898.00) was placed while GOLD!
    ('CUST-00718', 'Gold',     '2023-05-08', '2025-10-01', 0),
    ('CUST-00718', 'Platinum', '2025-10-01', NULL,         1),
    -- CUST-01893 (Samuel Malhotra): upgraded Silver -> Gold on 2026-01-01
    -- NOTE: All 5 orders in 2025 were placed while SILVER!
    ('CUST-01893', 'Silver',   '2025-03-28', '2026-01-01', 0),
    ('CUST-01893', 'Gold',     '2026-01-01', NULL,         1);

-- Point-in-time attribution query (matches ORD-003254 -> Gold, NOT Platinum!)
SELECT
    o.order_id,
    o.customer_id,
    o.order_date,
    o.order_amount_inr,
    c.loyalty_tier AS current_tier_wrong_for_history,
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
-- 2. Production Analytical VIEW: v_clean_delivered_orders
--    Centralizes business-safe filtering (excludes NULL delivery_date
--    and cancelled/processing/shipped rows) for BI tools & junior analysts.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW v_clean_delivered_orders AS
SELECT
    o.order_id,
    o.customer_id,
    c.city,
    c.loyalty_tier,
    o.order_date,
    o.delivery_date,
    DATEDIFF(o.delivery_date, o.order_date) AS delivery_days,
    o.payment_method,
    o.payment_status,
    o.order_amount_inr
FROM shop_orders o
INNER JOIN customers c ON o.customer_id = c.customer_id
WHERE o.order_status = 'DELIVERED'
  AND o.delivery_date IS NOT NULL;

-- ---------------------------------------------------------------------
-- 3. Pre-Aggregated Rollup Table: daily_ops_summary
--    Powers sub-10ms executive dashboards without scanning raw orders
--    or tickets on every page load. Populate nightly or via incremental job.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS daily_ops_summary (
    summary_date        DATE           NOT NULL,
    total_orders        INT            NOT NULL DEFAULT 0,
    delivered_orders    INT            NOT NULL DEFAULT 0,
    cancelled_orders    INT            NOT NULL DEFAULT 0,
    gross_revenue_inr   DECIMAL(14,2)  NOT NULL DEFAULT 0.00,
    tickets_created     INT            NOT NULL DEFAULT 0,
    urgent_tickets      INT            NOT NULL DEFAULT 0,
    updated_at          DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP
                        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT pk_daily_ops PRIMARY KEY (summary_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 4. Transactional Outbox Pattern (CDC / Reliable Event Publishing)
--    Write domain state AND event row in ONE ACID transaction so Kafka /
--    Debezium / worker pollers never lose or duplicate events on crash!
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS order_outbox (
    outbox_id      BIGINT       NOT NULL AUTO_INCREMENT,
    aggregate_type VARCHAR(40)  NOT NULL,
    aggregate_id   VARCHAR(32)  NOT NULL,
    event_type     VARCHAR(60)  NOT NULL,
    payload_json   JSON         NOT NULL,
    status         ENUM('PENDING', 'PUBLISHED', 'FAILED') NOT NULL DEFAULT 'PENDING',
    created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_order_outbox PRIMARY KEY (outbox_id),
    KEY idx_outbox_status_created (status, created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Atomic Dual-Write Example (domain update + outbox row share 1 COMMIT)
START TRANSACTION;

UPDATE shop_orders
SET payment_status = 'REFUNDED'
WHERE order_id = 'ORD-003254';

INSERT INTO order_outbox
    (aggregate_type, aggregate_id, event_type, payload_json, status)
VALUES (
    'ORDER',
    'ORD-003254',
    'order.refund.requested',
    JSON_OBJECT('order_id', 'ORD-003254', 'amount_inr', 6898.00, 'reason', 'DAMAGED_ITEM'),
    'PENDING'
);

ROLLBACK;  -- Use COMMIT; inside production service code.
