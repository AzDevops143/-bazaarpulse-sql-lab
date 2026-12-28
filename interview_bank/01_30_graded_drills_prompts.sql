-- =====================================================================
-- BazaarPulse Support Lab - 30 Graded SQL Interview Drills (Prompts)
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+
--   Q01-Q10: Easy   (Single-table, Dates, Strings, NULLs, Aggregates)
--   Q11-Q20: Medium (JOINs, Anti-joins, Self-joins, CASE WHEN, RFM)
--   Q21-Q30: Hard   (Windows, Gaps & Islands, Rolling Rev, Outliers, Funnel)
--
-- Hints & expected row-count/checksums ONLY — no SQL spoilers here!
-- Compare your answers with interview_bank/02_30_graded_drills_solutions.sql.
-- =====================================================================

USE bazaarpulse_lab;

-- =====================================================================
-- TIER 1: EASY (Q01-Q10)
-- =====================================================================

-- Q01: Active high-severity policy rules
--   List rule_id, rule_name, severity, sla_hours for active rules
--   (active_flag = 1) whose severity is HIGH or CRITICAL, sorted by
--   sla_hours ASC, rule_id ASC.
--   Hint: Filter with IN ('HIGH', 'CRITICAL').

-- Q02: Platinum customers signed up in 2024
--   Return customer_id, full_name, city, signup_date for Platinum
--   customers who signed up during calendar year 2024 (SARGable!).
--   Hint: Use >= '2024-01-01' AND < '2025-01-01'.

-- Q03: Customers missing phone numbers by city
--   Count customers where phone_number IS NULL per city, sorted highest
--   gap first (tie-break city ASC).
--   Hint: Never write phone_number = NULL.

-- Q04: Distinct product catalog count by category
--   For each category in order_items, count distinct product_name values
--   and total item rows. Sort by total item rows DESC.
--   Hint: Combine COUNT(DISTINCT ...) and COUNT(*).

-- Q05: High-value single line items (>= Rs 10,000)
--   List order_item_id, order_id, product_name, quantity, unit_price_inr,
--   and line_total_inr where quantity * unit_price_inr >= 10000, sorted
--   by line_total_inr DESC, order_item_id ASC.

-- Q06: Support ticket volume by channel and priority
--   Cross-tabulate helpdesk_tickets counts by channel and priority,
--   sorted by channel ASC, ticket_count DESC.

-- Q07: Email domain distribution
--   Extract the domain after '@' from customers.email_id and count
--   customers per domain, sorted highest first.
--   Hint: In MySQL 8 use SUBSTRING_INDEX(email_id, '@', -1).

-- Q08: Returned or cancelled orders without a delivery date
--   Count orders where order_status IN ('CANCELLED', 'RETURNED') AND
--   delivery_date IS NULL, grouped by order_status.

-- Q09: Defect detection source breakdown
--   For each detected_by value in defect_tags, return tag count and
--   percentage share of all 6,000 tags (rounded to 2 decimals).

-- Q10: Average QA handling time by decision
--   For each decision in ticket_qa_reviews, show review count, min,
--   max, and rounded average handling_minutes, sorted by avg DESC.


-- =====================================================================
-- TIER 2: MEDIUM (Q11-Q20)
-- =====================================================================

-- Q11: Customers with zero orders (Anti-Join)
--   Count zero-order customers by city using LEFT JOIN ... IS NULL,
--   sorted highest count first, city ASC.

-- Q12: Revenue & average order value by loyalty tier
--   Join customers and shop_orders (DELIVERED orders only) to show per
--   loyalty_tier: delivered_orders, distinct_customers, total_inr, avg_inr.

-- Q13: Unreviewed helpdesk tickets (Anti-Join)
--   Count helpdesk_tickets that have ZERO rows in ticket_qa_reviews,
--   broken down by ticket_status.
--   Hint: LEFT JOIN ticket_qa_reviews ... WHERE r.review_id IS NULL.

-- Q14: Order-item count distribution (basket size histogram)
--   Count how many orders have 1, 2, 3, or 4 line items in order_items.
--   Hint: Aggregate per order_id inside a CTE, then GROUP BY item_count.

-- Q15: Self-join — pairs of customers in Jaipur who signed up same date
--   Find unique pairs (c1.customer_id < c2.customer_id) in city='Jaipur'
--   sharing the exact same signup_date. Return both IDs, names, date.

-- Q16: Channel SLA resolution compliance (resolved tickets only)
--   For resolved tickets (resolved_at IS NOT NULL), compute total
--   resolved, avg resolution hours, and % resolved within 48 hours by
--   channel.

-- Q17: RFM Recency/Frequency/Monetary buckets (anchored at 2026-12-01)
--   Segment all 1,850 ordering customers by delivered+non-cancelled spend
--   (total_inr >= 15000 -> 'VIP', >= 7500 -> 'Core', else 'Emerging')
--   and return customer count + avg recency days + avg order count.

-- Q18: Orders containing BOTH Electronics AND Apparel (Basket Affinity)
--   Count distinct orders that contain at least one 'Electronics' line
--   AND at least one 'Apparel' line, plus their total order_amount_inr.
--   Hint: Deduplicate or use conditional HAVING COUNT(DISTINCT CASE...).

-- Q19: Top defect category per channel (deduplicated ticket grain)
--   Count distinct tickets per (channel, defect_category) and identify
--   which defect_category is #1 for each of the 4 channels.

-- Q20: Customer spend vs ticket burden (safe multi-CTE join)
--   For each loyalty_tier, join pre-aggregated customer spend and
--   pre-aggregated ticket count (never raw-join both!) to report:
--   customers, total_delivered_inr, total_tickets, tickets_per_10k_inr.


-- =====================================================================
-- TIER 3: HARD / PRINCIPAL (Q21-Q30)
-- =====================================================================

-- Q21: Top 3 highest-value orders per city (ROW_NUMBER with tie-breaker)
--   Rank DELIVERED orders within each city by order_amount_inr DESC,
--   order_id ASC, returning only ranks 1..3.

-- Q22: Rolling 7-day ticket volume (December 1..21, 2026)
--   Using a WITH RECURSIVE calendar spine, compute daily tickets AND
--   trailing 7-day rolling ticket sum (current row + 6 preceding days).

-- Q23: Rolling 3-month order revenue trend (2026 full year)
--   Aggregate shop_orders monthly for 2026, then compute current month
--   revenue, trailing 3-month rolling sum, and 3-month moving average.

-- Q24: Gaps & Islands — longest streak of active ticket days (Dec 2026)
--   Using the 2026-12-01..2026-12-21 calendar spine, find all contiguous
--   active-day streaks (ticket_cnt > 0) with start_date, end_date, and
--   streak_days. Sort longest streak first.
--   Hint: Classic date-minus-row_number island grouping!

-- Q25: First & Last order per repeat customer (FIRST_VALUE / LAST_VALUE)
--   For customers with >= 5 orders, return customer_id, order_count,
--   first_order_date, first_order_inr, last_order_date, last_order_inr,
--   and delta_inr. Return top 10 by delta_inr DESC.

-- Q26: Statistical Z-score outlier orders (|z| > 3.0)
--   Compute global mean and population std dev of order_amount_inr,
--   flag orders with z_score > 3.0, and return count + top 10 outliers.

-- Q27: IQR outlier detection on QA handling_minutes
--   Using NTILE(4) (or percentile ranking) across ticket_qa_reviews,
--   compute Q1, Q3, IQR, upper fence (Q3 + 1.5*IQR), and count how many
--   reviews exceed the upper fence.

-- Q28: End-to-end deduplicated conversion & escalation funnel
--   Compute distinct order counts & % of total orders across 4 stages:
--     1. Total Orders
--     2. Delivered Orders
--     3. Orders With >= 1 Ticket
--     4. Orders With >= 1 Ticket Reviewed Under POL-007

-- Q29: Repeat-issue customers (consecutive ticket gaps <= 7 days)
--   Using LAG(created_at) partitioned by customer_id, find customers who
--   opened two tickets within 7 days (<= 168 hours) of each other.
--   Return event_count, distinct_customers, and top 5 shortest gaps.

-- Q30: Pareto 80% revenue share customers (Cumulative Spend Window)
--   Rank all 1,850 ordering customers by total order_amount_inr DESC
--   and compute how many customers (and % of active customers) are
--   needed to reach cumulative 80.0% of total Rs 18,118,148.00 revenue.
