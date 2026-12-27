-- =====================================================================
-- BazaarPulse Support Lab - MySQL 8 Relational Schema
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- 100% synthetic Indian D2C marketplace & customer-support dataset
-- =====================================================================

DROP DATABASE IF EXISTS bazaarpulse_lab;
CREATE DATABASE bazaarpulse_lab
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE bazaarpulse_lab;

-- 1. Customers (~2,000 rows)
CREATE TABLE customers (
    customer_id    VARCHAR(12)  NOT NULL,
    full_name      VARCHAR(100) NOT NULL,
    email_id       VARCHAR(160) NOT NULL,
    phone_number   VARCHAR(20)  NULL,
    city           VARCHAR(40)  NOT NULL,
    signup_date    DATE         NOT NULL,
    loyalty_tier   ENUM('Standard', 'Silver', 'Gold', 'Platinum') NOT NULL DEFAULT 'Standard',
    pwd_hash       CHAR(64)     NOT NULL COMMENT 'Synthetic SHA-256 hex digest; never plaintext',
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email_id),
    CONSTRAINT uq_customers_phone UNIQUE (phone_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Shop Orders (~6,000 rows)
CREATE TABLE shop_orders (
    order_id          VARCHAR(12)   NOT NULL,
    customer_id       VARCHAR(12)   NOT NULL,
    order_date        DATE          NOT NULL,
    delivery_date     DATE          NULL,
    order_status      ENUM('DELIVERED', 'SHIPPED', 'PROCESSING', 'CANCELLED', 'RETURNED') NOT NULL,
    payment_method    ENUM('UPI', 'COD', 'CREDIT_CARD', 'DEBIT_CARD', 'NETBANKING', 'WALLET') NOT NULL,
    payment_status    ENUM('PAID', 'PENDING', 'FAILED', 'REFUNDED') NOT NULL,
    order_amount_inr  DECIMAL(10,2) NOT NULL,
    CONSTRAINT pk_shop_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_order_amount_nonneg CHECK (order_amount_inr >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Order Items (~9,000 rows)
CREATE TABLE order_items (
    order_item_id   VARCHAR(12)   NOT NULL,
    order_id        VARCHAR(12)   NOT NULL,
    product_name    VARCHAR(100)  NOT NULL,
    category        ENUM('Electronics', 'Apparel', 'Home & Kitchen', 'Beauty', 'Books', 'Fitness') NOT NULL,
    quantity        SMALLINT      NOT NULL,
    unit_price_inr  DECIMAL(10,2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_item_id),
    CONSTRAINT fk_items_order FOREIGN KEY (order_id)
        REFERENCES shop_orders (order_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_item_qty_pos CHECK (quantity > 0),
    CONSTRAINT chk_item_price_pos CHECK (unit_price_inr > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Policy Rules (12 rows)
CREATE TABLE policy_rules (
    rule_id      VARCHAR(10)  NOT NULL,
    rule_name    VARCHAR(100) NOT NULL,
    severity     ENUM('LOW', 'MEDIUM', 'HIGH', 'CRITICAL') NOT NULL,
    sla_hours    SMALLINT     NOT NULL,
    active_flag  TINYINT(1)   NOT NULL DEFAULT 1,
    CONSTRAINT pk_policy_rules PRIMARY KEY (rule_id),
    CONSTRAINT chk_sla_pos CHECK (sla_hours > 0),
    CONSTRAINT chk_active_bool CHECK (active_flag IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Helpdesk Tickets (~4,500 rows)
CREATE TABLE helpdesk_tickets (
    ticket_id         VARCHAR(12)  NOT NULL,
    order_id          VARCHAR(12)  NOT NULL,
    customer_id       VARCHAR(12)  NOT NULL,
    channel           ENUM('APP_CHAT', 'EMAIL', 'PHONE', 'WHATSAPP') NOT NULL,
    ticket_status     ENUM('OPEN', 'IN_PROGRESS', 'ESCALATED', 'RESOLVED', 'CLOSED') NOT NULL,
    priority          ENUM('LOW', 'MEDIUM', 'HIGH', 'URGENT') NOT NULL,
    customer_message  VARCHAR(300) NOT NULL,
    created_at        DATETIME     NOT NULL,
    resolved_at       DATETIME     NULL,
    CONSTRAINT pk_helpdesk_tickets PRIMARY KEY (ticket_id),
    CONSTRAINT fk_tickets_order FOREIGN KEY (order_id)
        REFERENCES shop_orders (order_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_tickets_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Defect Tags (~6,000 rows)
CREATE TABLE defect_tags (
    tag_id           VARCHAR(12) NOT NULL,
    ticket_id        VARCHAR(12) NOT NULL,
    defect_category  ENUM(
        'LATE_DELIVERY', 'DAMAGED_ITEM', 'MISSING_PART', 'WRONG_SIZE',
        'REFUND_DELAY', 'BILLING_ERROR', 'PACKAGING_ISSUE', 'QUALITY_MISMATCH'
    ) NOT NULL,
    detected_by      ENUM('CUSTOMER', 'QA_BOT', 'WAREHOUSE_SCAN') NOT NULL,
    logged_at        DATETIME    NOT NULL,
    CONSTRAINT pk_defect_tags PRIMARY KEY (tag_id),
    CONSTRAINT fk_tags_ticket FOREIGN KEY (ticket_id)
        REFERENCES helpdesk_tickets (ticket_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Ticket QA Reviews (~3,500 rows)
CREATE TABLE ticket_qa_reviews (
    review_id          VARCHAR(12)  NOT NULL,
    ticket_id          VARCHAR(12)  NOT NULL,
    reviewer_role      ENUM('L1_AGENT', 'L2_SPECIALIST', 'TEAM_LEAD', 'QA_AUDITOR') NOT NULL,
    triggered_rule_id  VARCHAR(10)  NULL,
    decision           ENUM('APPROVED', 'ESCALATED', 'NEEDS_INFO', 'REJECTED') NOT NULL,
    handling_minutes   DECIMAL(5,1) NOT NULL,
    reviewed_at        DATETIME     NOT NULL,
    CONSTRAINT pk_ticket_qa_reviews PRIMARY KEY (review_id),
    CONSTRAINT fk_reviews_ticket FOREIGN KEY (ticket_id)
        REFERENCES helpdesk_tickets (ticket_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_reviews_rule FOREIGN KEY (triggered_rule_id)
        REFERENCES policy_rules (rule_id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_handling_nonneg CHECK (handling_minutes >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Helpful secondary indexes for analytical queries
CREATE INDEX idx_orders_customer        ON shop_orders (customer_id);
CREATE INDEX idx_orders_payment_method  ON shop_orders (payment_method);
CREATE INDEX idx_orders_status          ON shop_orders (order_status);
CREATE INDEX idx_items_order            ON order_items (order_id);
CREATE INDEX idx_tickets_order          ON helpdesk_tickets (order_id);
CREATE INDEX idx_tickets_status_created ON helpdesk_tickets (ticket_status, created_at DESC);
CREATE INDEX idx_tags_category          ON defect_tags (defect_category);
CREATE INDEX idx_tags_ticket            ON defect_tags (ticket_id);
CREATE INDEX idx_reviews_rule_reviewed  ON ticket_qa_reviews (triggered_rule_id, reviewed_at DESC);
CREATE INDEX idx_reviews_role           ON ticket_qa_reviews (reviewer_role);
