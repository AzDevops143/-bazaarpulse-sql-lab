-- =====================================================================
-- BazaarPulse Support Lab - Fast CSV Import (MySQL 8 Alternative)
-- Run after sql/01_schema.sql. Replace <PATH_TO_REPO> with your folder.
--
-- Important MySQL 8 / Windows Notes:
--   1. Always use forward slashes (/) in <PATH_TO_REPO> on Windows, e.g.:
--        D:/NLP/bazaarpulse-sql-lab/data/customers.csv
--   2. All 7 CSVs use CRLF (\r\n) line endings, so LINES TERMINATED BY '\r\n'
--      is required to avoid trailing '\r' corrupting the last column.
--   3. Error 3948 (server disabled local_infile):
--        SET GLOBAL local_infile = 1;
--   4. Error 2068 (client disabled local_infile in MySQL Workbench):
--        Edit Connection -> Advanced -> Others: add OPT_LOCAL_INFILE=1
--      (or connect via CLI: mysql --local-infile=1 -u root -p)
-- =====================================================================

USE bazaarpulse_lab;

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/customers.csv'
INTO TABLE customers
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(customer_id, full_name, email_id, @phone_number, city, signup_date, loyalty_tier, pwd_hash)
SET phone_number = NULLIF(@phone_number, '');

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/shop_orders.csv'
INTO TABLE shop_orders
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(order_id, customer_id, order_date, @delivery_date, order_status, payment_method, payment_status, order_amount_inr)
SET delivery_date = NULLIF(@delivery_date, '');

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/order_items.csv'
INTO TABLE order_items
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(order_item_id, order_id, product_name, category, quantity, unit_price_inr);

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/policy_rules.csv'
INTO TABLE policy_rules
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(rule_id, rule_name, severity, sla_hours, active_flag);

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/helpdesk_tickets.csv'
INTO TABLE helpdesk_tickets
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(ticket_id, order_id, customer_id, channel, ticket_status, priority, customer_message, created_at, @resolved_at)
SET resolved_at = NULLIF(@resolved_at, '');

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/defect_tags.csv'
INTO TABLE defect_tags
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(tag_id, ticket_id, defect_category, detected_by, logged_at);

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/ticket_qa_reviews.csv'
INTO TABLE ticket_qa_reviews
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(review_id, ticket_id, reviewer_role, @triggered_rule_id, decision, handling_minutes, reviewed_at)
SET triggered_rule_id = NULLIF(@triggered_rule_id, '');
