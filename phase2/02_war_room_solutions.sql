-- =====================================================================
-- BazaarPulse Support Lab - Phase 2: Verified War Room Solutions
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8
-- Includes: Ch 1-3 Core Examples, 5 Brutal War Rooms (+ naive bugs!),
--           and Reference Solutions for Senior Stretch Cases W1-W3.
-- =====================================================================

USE bazaarpulse_lab;

-- =====================================================================
-- PART A: Chapter 1-3 Core Concept Queries
-- =====================================================================

-- Ch 1A: INNER JOIN orders -> customers (6,000 rows) vs LEFT JOIN anti-join (150 zero-order shoppers)
SELECT COUNT(*) AS inner_join_rows
FROM shop_orders o
INNER JOIN customers c ON o.customer_id = c.customer_id;

SELECT
    c.customer_id,
    c.full_name,
    c.city,
    c.loyalty_tier,
    c.signup_date
FROM customers c
LEFT JOIN shop_orders o ON c.customer_id = o.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;

-- Ch 1B: POL-007 M:N Fan-Out — Naive (200 rows) vs Pre-Aggregated / DISTINCT
SELECT
    COUNT(*)                    AS raw_join_rows,
    COUNT(DISTINCT r.review_id) AS distinct_reviews,
    COUNT(DISTINCT r.ticket_id) AS distinct_tickets
FROM ticket_qa_reviews r
INNER JOIN defect_tags d ON r.ticket_id = d.ticket_id
WHERE r.triggered_rule_id = 'POL-007';

-- Ch 2: City-wise Refund & Cancellation Rates (CTE + Conditional Aggregation)
SELECT
    c.city,
    COUNT(o.order_id)                                                            AS total_orders,
    SUM(CASE WHEN o.order_status = 'DELIVERED' THEN 1 ELSE 0 END)                AS delivered_cnt,
    SUM(CASE WHEN o.order_status = 'RETURNED'  THEN 1 ELSE 0 END)                AS returned_cnt,
    SUM(CASE WHEN o.order_status = 'CANCELLED' THEN 1 ELSE 0 END)                AS cancelled_cnt,
    ROUND(100.0 * SUM(CASE WHEN o.order_status = 'RETURNED' THEN 1 ELSE 0 END)
          / COUNT(o.order_id), 2)                                                AS return_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN o.order_status = 'CANCELLED' THEN 1 ELSE 0 END)
          / COUNT(o.order_id), 2)                                                AS cancel_rate_pct
FROM customers c
INNER JOIN shop_orders o ON c.customer_id = o.customer_id
GROUP BY c.city
ORDER BY return_rate_pct DESC, total_orders DESC;

-- Ch 3A: Top 2 Most Expensive Orders per loyalty_tier (ROW_NUMBER)
WITH ranked_orders AS (
    SELECT
        c.loyalty_tier,
        o.order_id,
        c.customer_id,
        c.city,
        o.order_amount_inr,
        ROW_NUMBER() OVER (
            PARTITION BY c.loyalty_tier
            ORDER BY o.order_amount_inr DESC, o.order_id ASC
        ) AS rn
    FROM shop_orders o
    INNER JOIN customers c ON o.customer_id = c.customer_id
)
SELECT loyalty_tier, rn, order_id, customer_id, city, order_amount_inr
FROM ranked_orders
WHERE rn <= 2
ORDER BY loyalty_tier ASC, rn ASC;

-- Ch 3B: RANK vs DENSE_RANK vs ROW_NUMBER (Real Tie on Customer Order Count)
WITH cust_order_counts AS (
    SELECT
        c.customer_id,
        c.full_name,
        c.city,
        COUNT(o.order_id) AS order_count
    FROM customers c
    INNER JOIN shop_orders o ON c.customer_id = o.customer_id
    GROUP BY c.customer_id, c.full_name, c.city
)
SELECT
    customer_id,
    full_name,
    city,
    order_count,
    ROW_NUMBER() OVER (ORDER BY order_count DESC, customer_id ASC) AS row_num,
    RANK()       OVER (ORDER BY order_count DESC)                  AS rnk,
    DENSE_RANK() OVER (ORDER BY order_count DESC)                  AS dense_rnk
FROM cust_order_counts
ORDER BY order_count DESC, customer_id ASC
LIMIT 10;

-- Ch 3C: Month-over-Month Revenue & LAG() Delta (Latest 6 Months of 2026)
WITH monthly_rev AS (
    SELECT
        DATE_FORMAT(order_date, '%Y-%m') AS ym,
        COUNT(*)                         AS order_count,
        ROUND(SUM(order_amount_inr), 2)  AS revenue_inr
    FROM shop_orders
    WHERE order_date >= '2026-06-01'
    GROUP BY DATE_FORMAT(order_date, '%Y-%m')
)
SELECT
    ym,
    order_count,
    revenue_inr,
    LAG(revenue_inr) OVER (ORDER BY ym ASC) AS prev_month_inr,
    ROUND(revenue_inr - LAG(revenue_inr) OVER (ORDER BY ym ASC), 2) AS mom_delta_inr,
    ROUND(100.0 * (revenue_inr - LAG(revenue_inr) OVER (ORDER BY ym ASC))
          / NULLIF(LAG(revenue_inr) OVER (ORDER BY ym ASC), 0), 2)  AS mom_pct
FROM monthly_rev
ORDER BY ym ASC;


-- =====================================================================
-- PART B: The 5 Brutal FDE War Rooms (+ Naive Buggy Traps!)
-- =====================================================================

-- ---------------------------------------------------------------------
-- WAR ROOM 1: Phantom Revenue Double-Counting (RETURNED Orders)
-- ---------------------------------------------------------------------
-- [NAIVE BUGGY QUERY] — Inflates INR by +Rs 769,859.00 (+62.66%)!
SELECT
    COUNT(*)                        AS naive_joined_rows,
    ROUND(SUM(o.order_amount_inr), 2) AS naive_inflated_inr
FROM shop_orders o
INNER JOIN helpdesk_tickets t ON o.order_id = t.order_id
INNER JOIN defect_tags d      ON t.ticket_id = d.ticket_id
WHERE o.order_status = 'RETURNED';

-- [CORRECT DEDUP QUERY A] — True deduplicated total (402 orders, Rs 1,228,658.00)
WITH returned_ticketed_orders AS (
    SELECT DISTINCT o.order_id, o.order_amount_inr
    FROM shop_orders o
    INNER JOIN helpdesk_tickets t ON o.order_id = t.order_id
    WHERE o.order_status = 'RETURNED'
)
SELECT
    COUNT(*)                      AS unique_returned_ticketed_orders,
    ROUND(SUM(order_amount_inr), 2) AS true_returned_inr
FROM returned_ticketed_orders;

-- [CORRECT DEDUP QUERY B] — Deduplicated per (order_id, defect_category)
-- Note: An order with 2 different defects still appears once in each category.
WITH order_defect_grain AS (
    SELECT DISTINCT o.order_id, o.order_amount_inr, d.defect_category
    FROM shop_orders o
    INNER JOIN helpdesk_tickets t ON o.order_id = t.order_id
    INNER JOIN defect_tags d      ON t.ticket_id = d.ticket_id
    WHERE o.order_status = 'RETURNED'
)
SELECT
    defect_category,
    COUNT(*)                        AS distinct_returned_orders,
    ROUND(SUM(order_amount_inr), 2) AS order_inr_exposed
FROM order_defect_grain
GROUP BY defect_category
ORDER BY order_inr_exposed DESC, defect_category ASC;


-- ---------------------------------------------------------------------
-- WAR ROOM 2: VIPs at Risk (Multi-CTE Retention List)
-- ---------------------------------------------------------------------
WITH vip_spend AS (
    SELECT
        c.customer_id,
        c.full_name,
        c.city,
        c.loyalty_tier,
        COUNT(o.order_id)               AS delivered_orders,
        ROUND(SUM(o.order_amount_inr), 2) AS delivered_spend_inr
    FROM customers c
    INNER JOIN shop_orders o ON c.customer_id = o.customer_id
    WHERE c.loyalty_tier IN ('Platinum', 'Gold')
      AND o.order_status = 'DELIVERED'
    GROUP BY c.customer_id, c.full_name, c.city, c.loyalty_tier
    HAVING SUM(o.order_amount_inr) >= 10000
),
multi_ticket_orders AS (
    SELECT
        o.customer_id,
        COUNT(DISTINCT o.order_id) AS multi_ticket_order_cnt,
        MAX(tkt_cnt)               AS max_tickets_on_one_order
    FROM (
        SELECT order_id, COUNT(*) AS tkt_cnt
        FROM helpdesk_tickets
        GROUP BY order_id
        HAVING COUNT(*) >= 2
    ) m
    INNER JOIN shop_orders o ON m.order_id = o.order_id
    GROUP BY o.customer_id
),
active_tickets AS (
    SELECT
        customer_id,
        COUNT(*) AS open_or_escalated_cnt
    FROM helpdesk_tickets
    WHERE ticket_status IN ('OPEN', 'ESCALATED')
    GROUP BY customer_id
)
SELECT
    v.customer_id,
    v.full_name,
    v.city,
    v.loyalty_tier,
    v.delivered_orders,
    v.delivered_spend_inr,
    m.max_tickets_on_one_order,
    a.open_or_escalated_cnt
FROM vip_spend v
INNER JOIN multi_ticket_orders m ON v.customer_id = m.customer_id
INNER JOIN active_tickets a      ON v.customer_id = a.customer_id
ORDER BY v.delivered_spend_inr DESC, v.customer_id ASC;


-- ---------------------------------------------------------------------
-- WAR ROOM 3: Ghost Policy & SLA Breach Audit
-- ---------------------------------------------------------------------
-- [NAIVE BUGGY QUERY] — Hides 607 unresolved (NULL resolved_at) rule reviews!
SELECT
    COUNT(*)                                                                  AS total_rule_reviews,
    SUM(CASE WHEN t.resolved_at IS NULL THEN 1 ELSE 0 END)                    AS hidden_unresolved_nulls,
    SUM(CASE WHEN TIMESTAMPDIFF(MINUTE, t.created_at, t.resolved_at) / 60.0
                  > p.sla_hours THEN 1 ELSE 0 END)                            AS visible_breaches
FROM ticket_qa_reviews r
INNER JOIN policy_rules p     ON r.triggered_rule_id = p.rule_id
INNER JOIN helpdesk_tickets t ON r.ticket_id = t.ticket_id;

-- [CORRECT QUERY A] — Resolved rule-triggered SLA breach rate by reviewer_role
SELECT
    r.reviewer_role,
    COUNT(*) AS resolved_rule_reviews,
    SUM(CASE WHEN TIMESTAMPDIFF(MINUTE, t.created_at, t.resolved_at) / 60.0
                  > p.sla_hours THEN 1 ELSE 0 END) AS sla_breaches,
    ROUND(100.0 * SUM(CASE WHEN TIMESTAMPDIFF(MINUTE, t.created_at, t.resolved_at) / 60.0
                                > p.sla_hours THEN 1 ELSE 0 END)
          / COUNT(*), 2) AS breach_rate_pct
FROM ticket_qa_reviews r
INNER JOIN policy_rules p     ON r.triggered_rule_id = p.rule_id
INNER JOIN helpdesk_tickets t ON r.ticket_id = t.ticket_id
WHERE t.resolved_at IS NOT NULL
GROUP BY r.reviewer_role
ORDER BY breach_rate_pct DESC, r.reviewer_role ASC;

-- [CORRECT QUERY B] — Ghost inactive policy check (POL-010, active_flag = 0)
SELECT
    p.rule_id,
    p.rule_name,
    p.active_flag,
    COUNT(r.review_id) AS unexpected_fire_count
FROM policy_rules p
INNER JOIN ticket_qa_reviews r ON p.rule_id = r.triggered_rule_id
WHERE p.active_flag = 0
GROUP BY p.rule_id, p.rule_name, p.active_flag;


-- ---------------------------------------------------------------------
-- WAR ROOM 4: First-Ticket Time-to-Complaint (ROW_NUMBER)
-- ---------------------------------------------------------------------
WITH first_ticket AS (
    SELECT
        t.order_id,
        t.ticket_id,
        t.channel,
        o.delivery_date,
        t.created_at,
        TIMESTAMPDIFF(MINUTE, CONCAT(o.delivery_date, ' 00:00:00'), t.created_at) / 1440.0
            AS days_after_delivery,
        ROW_NUMBER() OVER (
            PARTITION BY t.order_id
            ORDER BY t.created_at ASC, t.ticket_id ASC
        ) AS rn
    FROM helpdesk_tickets t
    INNER JOIN shop_orders o ON t.order_id = o.order_id
    WHERE o.delivery_date IS NOT NULL
)
SELECT
    channel,
    COUNT(*)                                                AS first_ticket_orders,
    ROUND(AVG(days_after_delivery), 2)                      AS avg_days_after_delivery,
    ROUND(MIN(days_after_delivery), 2)                      AS min_days_after_delivery,
    ROUND(MAX(days_after_delivery), 2)                      AS max_days_after_delivery,
    SUM(CASE WHEN days_after_delivery < 0 THEN 1 ELSE 0 END) AS pre_delivery_tickets
FROM first_ticket
WHERE rn = 1
GROUP BY channel
ORDER BY avg_days_after_delivery DESC, channel ASC;


-- ---------------------------------------------------------------------
-- WAR ROOM 5: City-Wise 80/20 Escalation Pareto (SUM OVER)
-- ---------------------------------------------------------------------
WITH city_defect_urgent AS (
    SELECT
        c.city,
        d.defect_category,
        COUNT(DISTINCT t.ticket_id) AS urgent_tickets
    FROM helpdesk_tickets t
    INNER JOIN customers c   ON t.customer_id = c.customer_id
    INNER JOIN defect_tags d ON t.ticket_id = d.ticket_id
    WHERE t.priority = 'URGENT'
      AND c.city IN ('Bengaluru', 'Mumbai')
    GROUP BY c.city, d.defect_category
),
pareto AS (
    SELECT
        city,
        defect_category,
        urgent_tickets,
        SUM(urgent_tickets) OVER (PARTITION BY city) AS city_total_urgent_tags,
        SUM(urgent_tickets) OVER (
            PARTITION BY city
            ORDER BY urgent_tickets DESC, defect_category ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_urgent_tags
    FROM city_defect_urgent
)
SELECT
    city,
    defect_category,
    urgent_tickets,
    ROUND(100.0 * urgent_tickets / city_total_urgent_tags, 2)         AS share_pct,
    ROUND(100.0 * cumulative_urgent_tags / city_total_urgent_tags, 2) AS cum_share_pct
FROM pareto
ORDER BY city ASC, urgent_tickets DESC, defect_category ASC;


-- =====================================================================
-- PART C: Senior Stretch Reference Solutions (W1-W3)
-- =====================================================================

-- STRETCH W1: Delivered orders with BOTH DAMAGED_ITEM and POL-007
SELECT
    COUNT(*)                        AS order_count,
    COUNT(DISTINCT o.customer_id)   AS distinct_customers,
    ROUND(SUM(o.order_amount_inr), 2) AS total_inr
FROM shop_orders o
WHERE o.order_status = 'DELIVERED'
  AND EXISTS (
      SELECT 1
      FROM helpdesk_tickets t
      INNER JOIN defect_tags d ON t.ticket_id = d.ticket_id
      WHERE t.order_id = o.order_id
        AND d.defect_category = 'DAMAGED_ITEM'
  )
  AND EXISTS (
      SELECT 1
      FROM helpdesk_tickets t
      INNER JOIN ticket_qa_reviews r ON t.ticket_id = r.ticket_id
      WHERE t.order_id = o.order_id
        AND r.triggered_rule_id = 'POL-007'
  );

-- STRETCH W2: Inter-Order Retention Gap by loyalty_tier (LAG)
WITH lagged_orders AS (
    SELECT
        c.loyalty_tier,
        o.customer_id,
        o.order_date,
        LAG(o.order_date) OVER (
            PARTITION BY o.customer_id
            ORDER BY o.order_date ASC, o.order_id ASC
        ) AS prev_order_date
    FROM shop_orders o
    INNER JOIN customers c ON o.customer_id = c.customer_id
)
SELECT
    loyalty_tier,
    COUNT(*)                                           AS gap_intervals,
    ROUND(AVG(DATEDIFF(order_date, prev_order_date)), 2) AS avg_days_between_orders,
    MIN(DATEDIFF(order_date, prev_order_date))         AS min_days,
    MAX(DATEDIFF(order_date, prev_order_date))         AS max_days
FROM lagged_orders
WHERE prev_order_date IS NOT NULL
GROUP BY loyalty_tier
ORDER BY avg_days_between_orders ASC, loyalty_tier ASC;

-- STRETCH W3: Category Ticket Rate (Safe Deduplicated Aggregation)
WITH order_categories AS (
    SELECT DISTINCT order_id, category
    FROM order_items
),
ticketed_orders AS (
    SELECT DISTINCT order_id
    FROM helpdesk_tickets
)
SELECT
    oc.category,
    COUNT(*)                                                                  AS category_orders,
    SUM(CASE WHEN t.order_id IS NOT NULL THEN 1 ELSE 0 END)                   AS ticketed_category_orders,
    ROUND(100.0 * SUM(CASE WHEN t.order_id IS NOT NULL THEN 1 ELSE 0 END)
          / COUNT(*), 2)                                                      AS ticket_rate_pct
FROM order_categories oc
LEFT JOIN ticketed_orders t ON oc.order_id = t.order_id
GROUP BY oc.category
ORDER BY ticket_rate_pct DESC, oc.category ASC;
