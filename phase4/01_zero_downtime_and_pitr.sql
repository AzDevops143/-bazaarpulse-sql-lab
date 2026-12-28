-- =====================================================================
-- BazaarPulse Support Lab - Phase 4: Zero-Downtime Migrations & PITR
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+ (InnoDB)
-- Topics: Online DDL (INSTANT/INPLACE), Expand-and-Contract dual-write
--         migration (loyalty_tier -> tier_code), gh-ost cutover, and
--         Binary Log Point-in-Time Recovery (PITR).
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- 1. Online DDL Algorithms in MySQL 8 (Always State Explicitly!)
--    Fails fast if MySQL cannot avoid a blocking COPY or table lock.
-- ---------------------------------------------------------------------
-- Adding a nullable column (metadata-only in MySQL 8.0.12+):
ALTER TABLE customers
    ADD COLUMN tier_code CHAR(3) NULL AFTER loyalty_tier,
    ALGORITHM=INSTANT;

-- Adding a secondary index without blocking concurrent writes:
ALTER TABLE shop_orders
    ADD INDEX idx_orders_status_date (order_status, order_date),
    ALGORITHM=INPLACE,
    LOCK=NONE;

-- ---------------------------------------------------------------------
-- 2. Expand-and-Contract: 4-Step Zero-Downtime Migration
--    Goal: Migrate customers.loyalty_tier ENUM -> compact tier_code
--          ('STD', 'SLV', 'GLD', 'PLT') with zero downtime & rollback!
-- ---------------------------------------------------------------------

-- STEP 1 [EXPAND]: Add nullable tier_code column (done above with INSTANT).
--   Old app versions keep reading/writing loyalty_tier untouched.

-- STEP 2 [DUAL-WRITE]: Deploy app code that writes BOTH loyalty_tier
--   AND tier_code on every new INSERT/UPDATE (or keep a temporary trigger):
--   DELIMITER //
--   CREATE TRIGGER trg_cust_tier_dual_write
--   BEFORE INSERT ON customers FOR EACH ROW
--   BEGIN
--       IF NEW.tier_code IS NULL THEN
--           SET NEW.tier_code = CASE NEW.loyalty_tier
--               WHEN 'Standard' THEN 'STD'
--               WHEN 'Silver'   THEN 'SLV'
--               WHEN 'Gold'     THEN 'GLD'
--               WHEN 'Platinum' THEN 'PLT'
--           END;
--       END IF;
--   END//
--   DELIMITER ;

-- STEP 3 [BACKFILL IN CHUNKS]: Populate historical rows in 1,000-row PK
--   batches so undo logs, replication lag, and row locks stay tiny!
--   (Repeat with @last_id = MAX(customer_id) from each batch.)
UPDATE customers
SET tier_code = CASE loyalty_tier
    WHEN 'Standard' THEN 'STD'
    WHEN 'Silver'   THEN 'SLV'
    WHEN 'Gold'     THEN 'GLD'
    WHEN 'Platinum' THEN 'PLT'
END
WHERE customer_id > ''
  AND tier_code IS NULL
ORDER BY customer_id ASC
LIMIT 1000;

-- Verify zero remaining NULLs BEFORE switching readers:
SELECT
    COUNT(*) AS total_customers,
    SUM(CASE WHEN tier_code IS NULL THEN 1 ELSE 0 END) AS remaining_nulls
FROM customers;

-- STEP 4 [SWITCH & CONTRACT]:
--   (a) Switch application reads from loyalty_tier -> tier_code.
--   (b) Bake in production for 7 days (instant rollback still possible!).
--   (c) Enforce NOT NULL once verified:
--       ALTER TABLE customers MODIFY COLUMN tier_code CHAR(3) NOT NULL,
--           ALGORITHM=INPLACE, LOCK=NONE;
--   (d) Drop trigger & deprecated loyalty_tier column in a separate deploy.

-- ---------------------------------------------------------------------
-- 3. gh-ost Shadow-Table Cutover Checklist (For 10-Crore-Row Tables)
-- ---------------------------------------------------------------------
-- When MySQL native ALTER still risks table copy / heavy MDL contention:
--   gh-ost \
--     --host=prod-primary.internal \
--     --database=bazaarpulse_lab \
--     --table=shop_orders \
--     --alter="ADD COLUMN tier_code CHAR(3) NULL" \
--     --chunk-size=1000 \
--     --max-lag-millis=500 \
--     --throttle-control-replicas="replica-1.internal,replica-2.internal" \
--     --cut-over=atomic \
--     --execute
--
-- Cutover Checklist:
--   [ ] Verify disk free space >= 2x table + indexes size
--   [ ] Confirm binlog_format=ROW & binlog_row_image=FULL
--   [ ] Dry-run first (omit --execute) & check replica lag baseline
--   [ ] Monitor critical load & threads_running throttle flags
--   [ ] Retain _shop_orders_del old table for 24h rollback window

-- ---------------------------------------------------------------------
-- 4. Binary Log Point-in-Time Recovery (PITR) Workflow
-- ---------------------------------------------------------------------
-- Scenario: Accidental `DELETE FROM shop_orders;` ran at 2026-12-28 14:32:10
-- Step 1: Inspect available binlogs (read-only metadata check)
--   SHOW BINARY LOGS;
--   SHOW MASTER STATUS;   -- (MySQL 8.4+: SHOW BINARY LOG STATUS;)
--
-- Step 2: Restore last clean nightly snapshot onto an isolated recovery host
--   gunzip < backup_2026_12_28_0200.sql.gz | mysql -h recovery-db -u root -p
--
-- Step 3: Locate the exact destructive event position inside binlog
--   mysqlbinlog --base64-output=DECODE-ROWS -v \
--     --start-datetime="2026-12-28 14:30:00" \
--     --stop-datetime="2026-12-28 14:35:00" \
--     mysql-bin.000142 | grep -B 5 -A 10 "DELETE"
--
-- Step 4: Replay binlog UP TO (--stop-position) the event right BEFORE
--         the bad DELETE, then verify row count & INR total!
--   mysqlbinlog \
--     --start-datetime="2026-12-28 02:00:00" \
--     --stop-position=4829104 \
--     mysql-bin.000142 | mysql -h recovery-db -u root -p bazaarpulse_lab
--
-- Step 5: Reconcile recovered DB against expected counts before cutover:
--   SELECT COUNT(*), ROUND(SUM(order_amount_inr), 2) FROM shop_orders;
