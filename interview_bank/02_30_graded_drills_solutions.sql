-- =====================================================================
-- BazaarPulse Support Lab - 30 Graded SQL Interview Drills (Solutions)
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+
-- Verified solutions for Q01-Q30 (Easy, Medium, Hard/Principal).
-- =====================================================================

USE bazaarpulse_lab;

-- =====================================================================
-- TIER 1: EASY (Q01-Q10)
-- =====================================================================

-- Q01: Active high-severity policy rules
SELECT rule_id, rule_name, severity, sla_hours
FROM policy_rules
WHERE active_flag = 1
  AND severity IN ('HIGH', 'CRITICAL')
ORDER BY sla_hours ASC, rule_id ASC;

-- Q02: Platinum customers signed up in 2024 (SARGable)
SELECT customer_id, full_name, city, signup_date
FROM customers
WHERE loyalty_tier = 'Platinum'
  AND signup_date >= '2024-01-01'
  AND signup_date <  '2025-01-01'
ORDER BY signup_date ASC, customer_id ASC;

-- Q03: Customers missing phone numbers by city
SELECT city, COUNT(*) AS missing_phone_cnt
FROM customers
WHERE phone_number IS NULL
GROUP BY city
ORDER BY missing_phone_cnt DESC, city ASC;

-- Q04: Distinct product catalog count by category
SELECT
    category,
    COUNT(DISTINCT product_name) AS distinct_products,
    COUNT(*)                     AS total_item_rows
FROM order_items
GROUP BY category
ORDER BY total_item_rows DESC, category ASC;

-- Q05: High-value single line items (>= Rs 10,000)
SELECT
    order_item_id,
    order_id,
    product_name,
    quantity,
    unit_price_inr,
    ROUND(quantity * unit_price_inr, 2) AS line_total_inr
FROM order_items
WHERE quantity * unit_price_inr >= 10000
ORDER BY line_total_inr DESC, order_item_id ASC;

-- Q06: Support ticket volume by channel and priority
SELECT channel, priority, COUNT(*) AS ticket_count
FROM helpdesk_tickets
GROUP BY channel, priority
ORDER BY channel ASC, ticket_count DESC, priority ASC;

-- Q07: Email domain distribution
SELECT
    SUBSTRING_INDEX(email_id, '@', -1) AS email_domain,
    COUNT(*)                           AS customer_count
FROM customers
GROUP BY email_domain
ORDER BY customer_count DESC, email_domain ASC;

-- Q08: Returned or cancelled orders without a delivery date
SELECT order_status, COUNT(*) AS order_count
FROM shop_orders
WHERE order_status IN ('CANCELLED', 'RETURNED')
  AND delivery_date IS NULL
GROUP BY order_status
ORDER BY order_count DESC;

-- Q09: Defect detection source breakdown
SELECT
    detected_by,
    COUNT(*) AS tag_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM defect_tags
GROUP BY detected_by
ORDER BY tag_count DESC, detected_by ASC;

-- Q10: Average QA handling time by decision
SELECT
    decision,
    COUNT(*)                          AS review_count,
    MIN(handling_minutes)             AS min_minutes,
    MAX(handling_minutes)             AS max_minutes,
    ROUND(AVG(handling_minutes), 2)   AS avg_minutes
FROM ticket_qa_reviews
GROUP BY decision
ORDER BY avg_minutes DESC, decision ASC;


-- =====================================================================
-- TIER 2: MEDIUM (Q11-Q20)
-- =====================================================================

-- Q11: Customers with zero orders (Anti-Join)
SELECT c.city, COUNT(*) AS zero_order_customers
FROM customers c
LEFT JOIN shop_orders o ON c.customer_id = o.customer_id
WHERE o.order_id IS NULL
GROUP BY c.city
ORDER BY zero_order_customers DESC, c.city ASC;

-- Q12: Revenue & average order value by loyalty tier (DELIVERED only)
SELECT
    c.loyalty_tier,
    COUNT(o.order_id)                AS delivered_orders,
    COUNT(DISTINCT c.customer_id)    AS distinct_customers,
    ROUND(SUM(o.order_amount_inr), 2) AS total_inr,
    ROUND(AVG(o.order_amount_inr), 2) AS avg_inr
FROM customers c
INNER JOIN shop_orders o ON c.customer_id = o.customer_id
WHERE o.order_status = 'DELIVERED'
GROUP BY c.loyalty_tier
ORDER BY total_inr DESC;

-- Q13: Unreviewed helpdesk tickets (Anti-Join)
SELECT t.ticket_status, COUNT(*) AS unreviewed_tickets
FROM helpdesk_tickets t
LEFT JOIN ticket_qa_reviews r ON t.ticket_id = r.ticket_id
WHERE r.review_id IS NULL
GROUP BY t.ticket_status
ORDER BY unreviewed_tickets DESC, t.ticket_status ASC;

-- Q14: Order-item count distribution (basket size histogram)
WITH basket_sizes AS (
    SELECT order_id, COUNT(*) AS item_count
    FROM order_items
    GROUP BY order_id
)
SELECT item_count, COUNT(*) AS order_count
FROM basket_sizes
GROUP BY item_count
ORDER BY item_count ASC;

-- Q15: Self-join — pairs of customers in Jaipur signed up same date
SELECT
    c1.customer_id AS cust_a,
    c1.full_name   AS name_a,
    c2.customer_id AS cust_b,
    c2.full_name   AS name_b,
    c1.signup_date
FROM customers c1
INNER JOIN customers c2
    ON c1.city = c2.city
   AND c1.signup_date = c2.signup_date
   AND c1.customer_id < c2.customer_id
WHERE c1.city = 'Jaipur'
ORDER BY c1.signup_date ASC, c1.customer_id ASC, c2.customer_id ASC;

-- Q16: Channel SLA resolution compliance (resolved tickets only)
SELECT
    channel,
    COUNT(*) AS resolved_tickets,
    ROUND(AVG(TIMESTAMPDIFF(MINUTE, created_at, resolved_at) / 60.0), 2) AS avg_res_hours,
    ROUND(100.0 * SUM(CASE WHEN TIMESTAMPDIFF(MINUTE, created_at, resolved_at) / 60.0 <= 48
                           THEN 1 ELSE 0 END) / COUNT(*), 2) AS within_48h_pct
FROM helpdesk_tickets
WHERE resolved_at IS NOT NULL
GROUP BY channel
ORDER BY within_48h_pct DESC, channel ASC;

-- Q17: RFM spend buckets (anchored at 2026-12-01)
WITH cust_rfm AS (
    SELECT
        customer_id,
        DATEDIFF('2026-12-01', MAX(order_date)) AS recency_days,
        COUNT(*)                                AS freq_orders,
        SUM(order_amount_inr)                   AS total_inr
    FROM shop_orders
    WHERE order_status <> 'CANCELLED'
    GROUP BY customer_id
),
bucketed AS (
    SELECT
        *,
        CASE
            WHEN total_inr >= 15000 THEN 'VIP'
            WHEN total_inr >= 7500  THEN 'Core'
            ELSE 'Emerging'
        END AS segment
    FROM cust_rfm
)
SELECT
    segment,
    COUNT(*)                   AS customer_count,
    ROUND(AVG(recency_days), 1) AS avg_recency_days,
    ROUND(AVG(freq_orders), 2)  AS avg_orders,
    ROUND(SUM(total_inr), 2)    AS segment_total_inr
FROM bucketed
GROUP BY segment
ORDER BY segment_total_inr DESC;

-- Q18: Orders containing BOTH Electronics AND Apparel
WITH dual_cat AS (
    SELECT order_id
    FROM order_items
    WHERE category IN ('Electronics', 'Apparel')
    GROUP BY order_id
    HAVING COUNT(DISTINCT category) = 2
)
SELECT
    COUNT(*)                        AS dual_category_orders,
    ROUND(SUM(o.order_amount_inr), 2) AS total_inr
FROM dual_cat d
INNER JOIN shop_orders o ON d.order_id = o.order_id;

-- Q19: Top defect category per channel (deduplicated ticket grain)
WITH chan_def AS (
    SELECT
        t.channel,
        d.defect_category,
        COUNT(DISTINCT t.ticket_id) AS ticket_cnt,
        ROW_NUMBER() OVER (
            PARTITION BY t.channel
            ORDER BY COUNT(DISTINCT t.ticket_id) DESC, d.defect_category ASC
        ) AS rn
    FROM helpdesk_tickets t
    INNER JOIN defect_tags d ON t.ticket_id = d.ticket_id
    GROUP BY t.channel, d.defect_category
)
SELECT channel, defect_category, ticket_cnt
FROM chan_def
WHERE rn = 1
ORDER BY ticket_cnt DESC, channel ASC;

-- Q20: Customer spend vs ticket burden (safe multi-CTE join)
WITH spend_by_cust AS (
    SELECT customer_id, SUM(order_amount_inr) AS delivered_inr
    FROM shop_orders
    WHERE order_status = 'DELIVERED'
    GROUP BY customer_id
),
tkts_by_cust AS (
    SELECT customer_id, COUNT(*) AS ticket_cnt
    FROM helpdesk_tickets
    GROUP BY customer_id
)
SELECT
    c.loyalty_tier,
    COUNT(c.customer_id)                        AS customers,
    ROUND(COALESCE(SUM(s.delivered_inr), 0), 2) AS total_delivered_inr,
    COALESCE(SUM(t.ticket_cnt), 0)              AS total_tickets,
    ROUND(10000.0 * COALESCE(SUM(t.ticket_cnt), 0)
          / NULLIF(SUM(s.delivered_inr), 0), 2) AS tickets_per_10k_inr
FROM customers c
LEFT JOIN spend_by_cust s ON c.customer_id = s.customer_id
LEFT JOIN tkts_by_cust t  ON c.customer_id = t.customer_id
GROUP BY c.loyalty_tier
ORDER BY tickets_per_10k_inr DESC;


-- =====================================================================
-- TIER 3: HARD / PRINCIPAL (Q21-Q30)
-- =====================================================================

-- Q21: Top 3 highest-value DELIVERED orders per city
WITH ranked_city AS (
    SELECT
        c.city,
        o.order_id,
        o.customer_id,
        o.order_amount_inr,
        ROW_NUMBER() OVER (
            PARTITION BY c.city
            ORDER BY o.order_amount_inr DESC, o.order_id ASC
        ) AS rn
    FROM shop_orders o
    INNER JOIN customers c ON o.customer_id = c.customer_id
    WHERE o.order_status = 'DELIVERED'
)
SELECT city, rn, order_id, customer_id, order_amount_inr
FROM ranked_city
WHERE rn <= 3
ORDER BY city ASC, rn ASC;

-- Q22: Rolling 7-day ticket volume (2026-12-01..2026-12-21)
WITH RECURSIVE cal (dt) AS (
    SELECT DATE('2026-12-01')
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM cal
    WHERE dt < '2026-12-21'
),
daily AS (
    SELECT c.dt, COUNT(t.ticket_id) AS ticket_cnt
    FROM cal c
    LEFT JOIN helpdesk_tickets t
      ON t.created_at >= CONCAT(c.dt, ' 00:00:00')
     AND t.created_at <  CONCAT(DATE_ADD(c.dt, INTERVAL 1 DAY), ' 00:00:00')
    GROUP BY c.dt
)
SELECT
    dt,
    ticket_cnt,
    SUM(ticket_cnt) OVER (
        ORDER BY dt ASC
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ) AS rolling_7d_tickets
FROM daily
ORDER BY dt ASC;

-- Q23: Rolling 3-month order revenue trend (2026 full year)
WITH monthly AS (
    SELECT
        DATE_FORMAT(order_date, '%Y-%m') AS ym,
        COUNT(*)                         AS order_count,
        ROUND(SUM(order_amount_inr), 2)  AS rev_inr
    FROM shop_orders
    WHERE order_date >= '2026-01-01'
      AND order_date <  '2027-01-01'
    GROUP BY DATE_FORMAT(order_date, '%Y-%m')
)
SELECT
    ym,
    order_count,
    rev_inr,
    ROUND(SUM(rev_inr) OVER (ORDER BY ym ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS rolling_3m_sum,
    ROUND(AVG(rev_inr) OVER (ORDER BY ym ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS rolling_3m_avg
FROM monthly
ORDER BY ym ASC;

-- Q24: Gaps & Islands — contiguous active-day ticket streaks (Dec 2026)
WITH RECURSIVE cal (dt) AS (
    SELECT DATE('2026-12-01')
    UNION ALL
    SELECT DATE_ADD(dt, INTERVAL 1 DAY)
    FROM cal
    WHERE dt < '2026-12-21'
),
active_days AS (
    SELECT c.dt
    FROM cal c
    LEFT JOIN helpdesk_tickets t
      ON t.created_at >= CONCAT(c.dt, ' 00:00:00')
     AND t.created_at <  CONCAT(DATE_ADD(c.dt, INTERVAL 1 DAY), ' 00:00:00')
    GROUP BY c.dt
    HAVING COUNT(t.ticket_id) > 0
),
islands AS (
    SELECT
        dt,
        DATE_SUB(dt, INTERVAL ROW_NUMBER() OVER (ORDER BY dt ASC) DAY) AS grp_key
    FROM active_days
)
SELECT
    MIN(dt)  AS start_date,
    MAX(dt)  AS end_date,
    COUNT(*) AS streak_days
FROM islands
GROUP BY grp_key
ORDER BY streak_days DESC, start_date ASC;

-- Q25: First & Last order per repeat customer (>= 5 orders)
WITH ordered AS (
    SELECT
        customer_id,
        order_id,
        order_date,
        order_amount_inr,
        COUNT(*) OVER (PARTITION BY customer_id) AS order_count,
        FIRST_VALUE(order_date) OVER (
            PARTITION BY customer_id ORDER BY order_date ASC, order_id ASC
        ) AS first_order_date,
        FIRST_VALUE(order_amount_inr) OVER (
            PARTITION BY customer_id ORDER BY order_date ASC, order_id ASC
        ) AS first_order_inr,
        LAST_VALUE(order_date) OVER (
            PARTITION BY customer_id ORDER BY order_date ASC, order_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS last_order_date,
        LAST_VALUE(order_amount_inr) OVER (
            PARTITION BY customer_id ORDER BY order_date ASC, order_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
        ) AS last_order_inr,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id ORDER BY order_date ASC, order_id ASC
        ) AS rn
    FROM shop_orders
)
SELECT
    customer_id,
    order_count,
    first_order_date,
    first_order_inr,
    last_order_date,
    last_order_inr,
    ROUND(last_order_inr - first_order_inr, 2) AS delta_inr
FROM ordered
WHERE rn = 1 AND order_count >= 5
ORDER BY delta_inr DESC, customer_id ASC
LIMIT 10;

-- Q26: Statistical Z-score outlier orders (|z| > 3.0)
WITH stats AS (
    SELECT
        AVG(order_amount_inr)    AS mean_inr,
        STDDEV_POP(order_amount_inr) AS std_inr
    FROM shop_orders
),
scored AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.order_date,
        o.order_amount_inr,
        ROUND((o.order_amount_inr - s.mean_inr) / s.std_inr, 2) AS z_score
    FROM shop_orders o
    CROSS JOIN stats s
)
SELECT order_id, customer_id, order_date, order_amount_inr, z_score
FROM scored
WHERE z_score > 3.0
ORDER BY z_score DESC, order_id ASC;

-- Q27: IQR outlier detection on QA handling_minutes
WITH quartiles AS (
    SELECT
        handling_minutes,
        NTILE(4) OVER (ORDER BY handling_minutes ASC, review_id ASC) AS q
    FROM ticket_qa_reviews
),
bounds AS (
    SELECT
        MAX(CASE WHEN q = 1 THEN handling_minutes END) AS q1,
        MAX(CASE WHEN q = 3 THEN handling_minutes END) AS q3
    FROM quartiles
)
SELECT
    b.q1,
    b.q3,
    ROUND(b.q3 - b.q1, 2) AS iqr,
    ROUND(b.q3 + 1.5 * (b.q3 - b.q1), 2) AS upper_fence,
    SUM(CASE WHEN r.handling_minutes > b.q3 + 1.5 * (b.q3 - b.q1) THEN 1 ELSE 0 END) AS outlier_count
FROM ticket_qa_reviews r
CROSS JOIN bounds b
GROUP BY b.q1, b.q3;

-- Q28: End-to-end deduplicated conversion & escalation funnel
WITH order_flags AS (
    SELECT
        o.order_id,
        CASE WHEN o.order_status = 'DELIVERED' THEN 1 ELSE 0 END AS is_delivered,
        CASE WHEN EXISTS (
            SELECT 1 FROM helpdesk_tickets t WHERE t.order_id = o.order_id
        ) THEN 1 ELSE 0 END AS has_ticket,
        CASE WHEN EXISTS (
            SELECT 1 FROM helpdesk_tickets t
            INNER JOIN ticket_qa_reviews r ON t.ticket_id = r.ticket_id
            WHERE t.order_id = o.order_id AND r.triggered_rule_id = 'POL-007'
        ) THEN 1 ELSE 0 END AS has_pol007
    FROM shop_orders o
)
SELECT '1_Total_Orders' AS stage, COUNT(*) AS orders, 100.00 AS pct_of_total FROM order_flags
UNION ALL
SELECT '2_Delivered_Orders', SUM(is_delivered), ROUND(100.0 * SUM(is_delivered) / COUNT(*), 2) FROM order_flags
UNION ALL
SELECT '3_Orders_With_Ticket', SUM(has_ticket), ROUND(100.0 * SUM(has_ticket) / COUNT(*), 2) FROM order_flags
UNION ALL
SELECT '4_Orders_With_POL007', SUM(has_pol007), ROUND(100.0 * SUM(has_pol007) / COUNT(*), 2) FROM order_flags;

-- Q29: Repeat-issue customers (consecutive ticket gaps <= 7 days / 168 hrs)
WITH lagged AS (
    SELECT
        customer_id,
        ticket_id,
        created_at,
        LAG(created_at) OVER (
            PARTITION BY customer_id ORDER BY created_at ASC, ticket_id ASC
        ) AS prev_created_at
    FROM helpdesk_tickets
)
SELECT
    customer_id,
    ticket_id,
    prev_created_at,
    created_at,
    ROUND(TIMESTAMPDIFF(MINUTE, prev_created_at, created_at) / 60.0, 2) AS gap_hours
FROM lagged
WHERE prev_created_at IS NOT NULL
  AND TIMESTAMPDIFF(MINUTE, prev_created_at, created_at) <= 168 * 60
ORDER BY gap_hours ASC, ticket_id ASC;

-- Q30: Pareto 80% revenue share customers
WITH cust_spend AS (
    SELECT customer_id, ROUND(SUM(order_amount_inr), 2) AS total_inr
    FROM shop_orders
    GROUP BY customer_id
),
cum AS (
    SELECT
        customer_id,
        total_inr,
        ROW_NUMBER() OVER (ORDER BY total_inr DESC, customer_id ASC) AS cust_rank,
        COUNT(*) OVER () AS total_active_customers,
        SUM(total_inr) OVER (ORDER BY total_inr DESC, customer_id ASC
                             ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_inr,
        SUM(total_inr) OVER () AS grand_total_inr
    FROM cust_spend
)
SELECT
    MIN(cust_rank) AS customers_to_reach_80pct,
    MAX(total_active_customers) AS total_active_customers,
    ROUND(100.0 * MIN(cust_rank) / MAX(total_active_customers), 2) AS pct_of_customers,
    MAX(grand_total_inr) AS grand_total_inr
FROM cum
WHERE cum_inr >= 0.80 * grand_total_inr;
