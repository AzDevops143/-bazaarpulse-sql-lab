-- =====================================================================
-- BazaarPulse Support Lab - Phase 3: Transactions, Locking & Idempotency
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+ (InnoDB)
-- Demonstrates safe concurrent refunds, idempotency keys, isolation
-- levels, and deterministic lock ordering to prevent deadlocks.
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- 1. Idempotent Refund Ledger DDL
--    UNIQUE (order_id, idempotency_key) makes double-clicks and retry
--    webhooks physically impossible to insert twice at the DB layer!
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS refund_ledger (
    refund_id        BIGINT        NOT NULL AUTO_INCREMENT,
    order_id         VARCHAR(12)   NOT NULL,
    idempotency_key  VARCHAR(64)   NOT NULL,
    refund_amount_inr DECIMAL(10,2) NOT NULL,
    refund_status    ENUM('INITIATED', 'SUCCEEDED', 'FAILED') NOT NULL DEFAULT 'INITIATED',
    created_at       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_refund_ledger PRIMARY KEY (refund_id),
    CONSTRAINT uq_refund_idem UNIQUE (order_id, idempotency_key),
    CONSTRAINT fk_refund_order FOREIGN KEY (order_id)
        REFERENCES shop_orders (order_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_refund_pos CHECK (refund_amount_inr > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---------------------------------------------------------------------
-- 2. Safe Atomic Refund Transaction (Pessimistic Locking + Idempotency)
--    Run inside a stored procedure or application service layer.
-- ---------------------------------------------------------------------
START TRANSACTION;

-- Step A: Lock the parent order row exclusively until COMMIT / ROLLBACK
--         Concurrent worker B blocks here until worker A finishes.
SELECT order_id, order_amount_inr, order_status, payment_status
FROM shop_orders
WHERE order_id = 'ORD-003254'
FOR UPDATE;

-- Step B: Verify remaining refundable balance (application checks this!)
SELECT COALESCE(SUM(refund_amount_inr), 0.00) AS already_refunded_inr
FROM refund_ledger
WHERE order_id = 'ORD-003254'
  AND refund_status IN ('INITIATED', 'SUCCEEDED')
FOR UPDATE;

-- Step C: Insert ledger record guarded by UNIQUE (order_id, idempotency_key).
--         If webhook retries with the SAME key, MySQL raises Error 1062
--         (Duplicate entry) — catch and return existing refund safely!
INSERT INTO refund_ledger (order_id, idempotency_key, refund_amount_inr, refund_status)
VALUES ('ORD-003254', 'rzp_evt_demo_001', 1500.00, 'SUCCEEDED');

-- Step D: Update parent order payment_status only if fully refunded:
-- UPDATE shop_orders
-- SET payment_status = 'REFUNDED'
-- WHERE order_id = 'ORD-003254';

-- Commit releases all row locks atomically; ROLLBACK undoes everything!
ROLLBACK;  -- Change to COMMIT; when executing intentionally in your sandbox.

-- ---------------------------------------------------------------------
-- 3. Checking & Comparing InnoDB Isolation Levels
-- ---------------------------------------------------------------------
SELECT @@transaction_isolation AS current_isolation_level;

-- MySQL 8 default: REPEATABLE READ
--   - Prevents dirty reads & non-repeatable reads via MVCC snapshots.
--   - Uses next-key/gap locks on range FOR UPDATE statements (can cause
--     deadlocks under heavy write concurrency).
--
-- Alternative for high-concurrency OLTP: READ COMMITTED
--   - Every SELECT sees the latest committed snapshot (no gap locks on
--     most index range scans, fewer deadlocks).
--
-- Demo (session-scoped only; never change global blindly):
-- SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;
-- SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;

-- ---------------------------------------------------------------------
-- 4. Deadlock Prevention: Deterministic Lock Ordering
--    If Worker 1 locks ORD-000010 then ORD-000020 while Worker 2 locks
--    ORD-000020 then ORD-000010, InnoDB detects a deadlock (Error 1213).
--
--    RULE: Always lock multi-row batches in sorted PK order (ORDER BY)!
-- ---------------------------------------------------------------------
START TRANSACTION;

SELECT order_id, payment_status
FROM shop_orders
WHERE order_id IN ('ORD-000020', 'ORD-000010')
ORDER BY order_id ASC
FOR UPDATE;

-- Update both rows cleanly in the exact same order, then COMMIT/ROLLBACK:
ROLLBACK;
