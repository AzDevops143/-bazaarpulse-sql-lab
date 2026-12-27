-- =====================================================================
-- BazaarPulse Support Lab - Verified Solutions (MySQL 8)
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Includes 4 Chapter 3 Practice Queries + Solutions for Labs 1-6.
-- =====================================================================

USE bazaarpulse_lab;

-- =====================================================================
-- PART A: Chapter 3 Foundation Practice Queries
-- =====================================================================

-- Practice 1 (SELECT / WHERE / IS NULL):
-- Customers who have not provided a phone number (contact gap audit).
SELECT customer_id, full_name, email_id, city, loyalty_tier
FROM customers
WHERE phone_number IS NULL
ORDER BY customer_id;

-- Practice 2 (COUNT(*) vs COUNT(col) vs COUNT(DISTINCT col)):
-- Spot NULL triggered_rule_id entries and repeated ticket reviews.
SELECT
    COUNT(*)                           AS total_review_rows,
    COUNT(triggered_rule_id)           AS reviews_with_rule,
    COUNT(DISTINCT triggered_rule_id)  AS distinct_rules_triggered,
    COUNT(DISTINCT ticket_id)          AS distinct_tickets_reviewed
FROM ticket_qa_reviews;

-- Practice 3 (DISTINCT):
-- List every unique city and loyalty tier combination present.
SELECT DISTINCT city, loyalty_tier
FROM customers
ORDER BY city ASC, loyalty_tier ASC;

-- Practice 4 (LIKE pattern matching):
-- Find helpdesk tickets whose message mentions a UPI issue.
SELECT ticket_id, order_id, channel, ticket_status, customer_message
FROM helpdesk_tickets
WHERE customer_message LIKE '%UPI%'
ORDER BY created_at DESC, ticket_id DESC;


-- =====================================================================
-- PART B: FDE Phase 1 SQL Challenge Labs (Labs 1-6)
-- =====================================================================

-- LAB 1: 10 most recently created OPEN helpdesk tickets
SELECT
    ticket_id,
    order_id,
    channel,
    priority,
    created_at,
    customer_message
FROM helpdesk_tickets
WHERE ticket_status = 'OPEN'
ORDER BY created_at DESC, ticket_id DESC
LIMIT 10;

-- LAB 2: Order counts by payment_method, ranked most-used first (+ total INR)
SELECT
    payment_method,
    COUNT(*)                       AS order_count,
    ROUND(SUM(order_amount_inr), 2) AS total_inr
FROM shop_orders
GROUP BY payment_method
ORDER BY order_count DESC;

-- LAB 3: defect_category values appearing more than 800 times
SELECT
    defect_category,
    COUNT(*) AS tag_count
FROM defect_tags
GROUP BY defect_category
HAVING COUNT(*) > 800
ORDER BY tag_count DESC;

-- LAB 4: QA reviewer workload by reviewer_role
SELECT
    reviewer_role,
    COUNT(*)                          AS total_reviews,
    COUNT(DISTINCT ticket_id)         AS distinct_tickets,
    ROUND(AVG(handling_minutes), 2)   AS avg_handling_minutes
FROM ticket_qa_reviews
GROUP BY reviewer_role
ORDER BY total_reviews DESC;

-- LAB 5 (Part A): Every review event triggered by POL-007 (newest first)
SELECT
    review_id,
    ticket_id,
    decision,
    reviewed_at
FROM ticket_qa_reviews
WHERE triggered_rule_id = 'POL-007'
ORDER BY reviewed_at DESC, review_id DESC;

-- LAB 5 (Part B): Total count of POL-007 review events
SELECT COUNT(*) AS pol_007_review_count
FROM ticket_qa_reviews
WHERE triggered_rule_id = 'POL-007';

-- LAB 6: Normalization reasoning (one crisp sentence)
-- Because the schema is normalized, ticket_qa_reviews stores only QA review
-- events (keyed by review_id with ticket_id and triggered_rule_id) and does
-- not duplicate defect_category, so connecting a POL-007 review to its defect
-- labels requires a JOIN with defect_tags on ticket_id.
