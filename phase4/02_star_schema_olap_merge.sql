-- =====================================================================
-- BazaarPulse Support Lab - Phase 4: Star Schema & Idempotent MERGE
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+ (InnoDB)
-- Implements a clean OLAP Star Schema (dim_customers, dim_date,
-- fact_orders) populated via idempotent INSERT ... ON DUPLICATE KEY
-- UPDATE (MySQL's equivalent of ANSI SQL MERGE).
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- 1. Star Schema DDL (Dimensions + Fact Table)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS dim_customers (
    customer_id   VARCHAR(12)  NOT NULL,
    full_name     VARCHAR(100) NOT NULL,
    city          VARCHAR(40)  NOT NULL,
    loyalty_tier  ENUM('Standard', 'Silver', 'Gold', 'Platinum') NOT NULL,
    tier_code     CHAR(3)      NOT NULL,
    signup_date   DATE         NOT NULL,
    updated_at    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
                  ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT pk_dim_customers PRIMARY KEY (customer_id),
    KEY idx_dim_cust_city (city),
    KEY idx_dim_cust_tier (tier_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS dim_date (
    date_key      INT         NOT NULL COMMENT 'YYYYMMDD surrogate integer key',
    calendar_date DATE        NOT NULL,
    cal_year      SMALLINT    NOT NULL,
    cal_quarter   TINYINT     NOT NULL,
    cal_month     TINYINT     NOT NULL,
    cal_day       TINYINT     NOT NULL,
    is_weekend    TINYINT(1)  NOT NULL,
    CONSTRAINT pk_dim_date PRIMARY KEY (date_key),
    CONSTRAINT uq_dim_date_cal UNIQUE (calendar_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS fact_orders (
    order_id          VARCHAR(12)   NOT NULL,
    customer_id       VARCHAR(12)   NOT NULL,
    order_date_key    INT           NOT NULL,
    order_date        DATE          NOT NULL,
    delivery_date     DATE          NULL,
    order_status      ENUM('DELIVERED', 'SHIPPED', 'PROCESSING', 'CANCELLED', 'RETURNED') NOT NULL,
    payment_method    ENUM('UPI', 'COD', 'CREDIT_CARD', 'DEBIT_CARD', 'NETBANKING', 'WALLET') NOT NULL,
    payment_status    ENUM('PAID', 'PENDING', 'FAILED', 'REFUNDED') NOT NULL,
    order_amount_inr  DECIMAL(10,2) NOT NULL,
    loaded_at         DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP
                      ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT pk_fact_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_fact_cust FOREIGN KEY (customer_id)
        REFERENCES dim_customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_fact_date FOREIGN KEY (order_date_key)
        REFERENCES dim_date (date_key)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    KEY idx_fact_date_status (order_date_key, order_status),
    KEY idx_fact_city_lookup (customer_id, order_amount_inr)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 2. Idempotent Warehouse Load (MySQL 8 MERGE Pattern)
--    Safe to re-run N times: produces IDENTICAL rows and INR totals!
-- ---------------------------------------------------------------------

-- Load Dimension 1: dim_customers (2,000 rows)
-- (Wrapped in derived table alias `new_row` — valid & deprecation-free in MySQL 8.0.19+ / 8.4+!)
INSERT INTO dim_customers
    (customer_id, full_name, city, loyalty_tier, tier_code, signup_date)
SELECT * FROM (
    SELECT
        c.customer_id,
        c.full_name,
        c.city,
        c.loyalty_tier,
        CASE c.loyalty_tier
            WHEN 'Standard' THEN 'STD'
            WHEN 'Silver'   THEN 'SLV'
            WHEN 'Gold'     THEN 'GLD'
            WHEN 'Platinum' THEN 'PLT'
        END AS tier_code,
        c.signup_date
    FROM customers c
) AS new_row
ON DUPLICATE KEY UPDATE
    full_name    = new_row.full_name,
    city         = new_row.city,
    loyalty_tier = new_row.loyalty_tier,
    tier_code    = new_row.tier_code,
    signup_date  = new_row.signup_date;

-- Load Dimension 2: dim_date (all distinct order dates)
INSERT INTO dim_date
    (date_key, calendar_date, cal_year, cal_quarter, cal_month, cal_day, is_weekend)
SELECT * FROM (
    SELECT DISTINCT
        CAST(DATE_FORMAT(o.order_date, '%Y%m%d') AS UNSIGNED) AS date_key,
        o.order_date                                          AS calendar_date,
        YEAR(o.order_date)                                    AS cal_year,
        QUARTER(o.order_date)                                 AS cal_quarter,
        MONTH(o.order_date)                                   AS cal_month,
        DAY(o.order_date)                                     AS cal_day,
        CASE WHEN DAYOFWEEK(o.order_date) IN (1, 7) THEN 1 ELSE 0 END AS is_weekend
    FROM shop_orders o
) AS new_row
ON DUPLICATE KEY UPDATE
    cal_year    = new_row.cal_year,
    cal_quarter = new_row.cal_quarter,
    cal_month   = new_row.cal_month,
    cal_day     = new_row.cal_day,
    is_weekend  = new_row.is_weekend;

-- Load Fact Table: fact_orders (6,000 rows, Rs 18,118,148.00)
INSERT INTO fact_orders
    (order_id, customer_id, order_date_key, order_date, delivery_date,
     order_status, payment_method, payment_status, order_amount_inr)
SELECT * FROM (
    SELECT
        o.order_id,
        o.customer_id,
        CAST(DATE_FORMAT(o.order_date, '%Y%m%d') AS UNSIGNED) AS order_date_key,
        o.order_date,
        o.delivery_date,
        o.order_status,
        o.payment_method,
        o.payment_status,
        o.order_amount_inr
    FROM shop_orders o
) AS new_row
ON DUPLICATE KEY UPDATE
    customer_id      = new_row.customer_id,
    order_date_key   = new_row.order_date_key,
    order_date       = new_row.order_date,
    delivery_date    = new_row.delivery_date,
    order_status     = new_row.order_status,
    payment_method   = new_row.payment_method,
    payment_status   = new_row.payment_status,
    order_amount_inr = new_row.order_amount_inr;

-- ---------------------------------------------------------------------
-- 3. Reconciliation Audit Query (OLTP vs OLAP Fact Table)
-- ---------------------------------------------------------------------
SELECT
    'OLTP_shop_orders'               AS layer,
    COUNT(*)                         AS order_count,
    COUNT(DISTINCT customer_id)      AS active_customers,
    ROUND(SUM(order_amount_inr), 2)  AS total_inr
FROM shop_orders
UNION ALL
SELECT
    'OLAP_fact_orders',
    COUNT(*),
    COUNT(DISTINCT customer_id),
    ROUND(SUM(order_amount_inr), 2)
FROM fact_orders;
