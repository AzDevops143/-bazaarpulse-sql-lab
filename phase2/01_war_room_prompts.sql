-- =====================================================================
-- BazaarPulse Support Lab - Phase 2: Brutal SQL War Rooms (Prompts)
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8
-- Topics: JOINs, Fan-Out Control, CTEs, CASE WHEN, SLA Date Math,
--         Window Functions (ROW_NUMBER, RANK, DENSE_RANK, LAG, SUM OVER)
--
-- Compare your solutions against phase2/02_war_room_solutions.sql after
-- attempting each case! Stretch cases W1-W3 have no SQL spoilers here.
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- WAR ROOM 1: Phantom Revenue Double-Counting (Finance VP Escalation)
-- Slack Prompt:
--   "Our ops sheet says RETURNED orders with tickets are worth nearly
--    Rs 20 lakh — MORE than all returned orders company-wide! Something
--    is broken. Give me (a) the exact inflated naive total, (b) the TRUE
--    deduplicated total INR of RETURNED orders that have at least one
--    ticket, and (c) deduplicated RETURNED order INR per defect_category."
-- Hint:
--   Joining shop_orders -> helpdesk_tickets -> defect_tags multiplies
--   order rows (fan-out). Deduplicate to (order_id) or
--   (order_id, defect_category) inside a CTE BEFORE summing INR.
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- WAR ROOM 2: VIPs at Risk (Head of Retention & CX)
-- Slack Prompt:
--   "Pull our urgent churn-risk VIP list: Platinum or Gold customers
--    who have spent >= Rs 10,000 on DELIVERED orders, experienced >= 2
--    tickets on a SINGLE order, AND still have >= 1 OPEN or ESCALATED
--    ticket right now. Sort by delivered spend descending."
-- Hint:
--   Split into 3 clean CTEs (vip_spend, multi_ticket_orders,
--   active_tickets) so joins never inflate SUM(order_amount_inr).
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- WAR ROOM 3: Ghost Policy & SLA Breach Audit (QA Director)
-- Slack Prompt:
--   "Two questions before our Monday audit:
--    (a) For rule-triggered reviews on RESOLVED tickets (resolved_at
--        IS NOT NULL), show per reviewer_role: resolved rule reviews,
--        SLA breaches (hours from created_at to resolved_at > sla_hours),
--        and breach rate %. Also report how many rule-triggered reviews
--        still have NULL resolved_at so we don't hide open breaches.
--    (b) Confirm whether inactive policy rule POL-010 (active_flag = 0)
--        is still firing in ticket_qa_reviews, and count how often."
-- Hint:
--   In MySQL 8, use TIMESTAMPDIFF(MINUTE, t.created_at, t.resolved_at) / 60.0
--   for fractional hours (avoid integer truncation with HOUR!).
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- WAR ROOM 4: First-Ticket Time-to-Complaint (Logistics Lead)
-- Slack Prompt:
--   "For every delivered order (delivery_date IS NOT NULL) that has a
--    ticket, look ONLY at its FIRST ticket chronologically. By channel,
--    report ticket count, average/min/max days from delivery_date to
--    created_at, and how many were raised BEFORE delivery (< 0 days)."
-- Hint:
--   Use ROW_NUMBER() OVER (PARTITION BY t.order_id
--   ORDER BY t.created_at ASC, t.ticket_id ASC) = 1 inside a CTE.
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- WAR ROOM 5: City-Wise 80/20 Escalation Pareto (COO)
-- Slack Prompt:
--   "For Bengaluru and Mumbai, rank defect_category by distinct URGENT
--    ticket count. Show each category's share % and running cumulative
--    share % within its city so we know which defects drive ~80% of
--    urgent escalations."
-- Hint:
--   Aggregate distinct URGENT tickets per (city, defect_category) first,
--   then use SUM(urgent_tkts) OVER (PARTITION BY city ORDER BY
--   urgent_tkts DESC, defect_category ASC ROWS UNBOUNDED PRECEDING).
-- ---------------------------------------------------------------------
-- Write your query below:



-- =====================================================================
-- SENIOR STRETCH CASES (W1-W3) — Unsolved Homework (Checksums Only)
-- =====================================================================

-- ---------------------------------------------------------------------
-- STRETCH W1: Repeat-Defect High-Severity Cohort
-- Prompt:
--   Find all DELIVERED orders that have BOTH at least one 'DAMAGED_ITEM'
--   defect tag AND at least one review event where triggered_rule_id =
--   'POL-007'. Return: order_count, distinct_customers, total_inr
--   (deduplicated at order grain — NO double-counting!).
-- Hint:
--   Use EXISTS subqueries (or DISTINCT order_id CTEs) anchored on
--   shop_orders so every qualifying order contributes exactly once.
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- STRETCH W2: Inter-Order Retention Gap (LAG on Customer Orders)
-- Prompt:
--   For every customer with 2+ orders, compute the gap in days between
--   each order and that customer's immediately preceding order (using
--   LAG(order_date) ordered by order_date ASC, order_id ASC). Group by
--   loyalty_tier and report: gap_intervals, avg_days_between_orders
--   (rounded to 2 decimals), min_days, and max_days.
-- Hint:
--   Exclude each customer's first order (WHERE prev_order_date IS NOT NULL)
--   and use DATEDIFF(order_date, prev_order_date) in MySQL 8.
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- STRETCH W3: Category Ticket Rate (Safe Multi-Table Aggregation)
-- Prompt:
--   For each of the 6 product categories in order_items, compute:
--     1. distinct orders containing that category (category_orders)
--     2. how many of those orders received >= 1 helpdesk ticket
--     3. ticket_rate_pct (rounded to 2 decimals)
--   Rank highest ticket_rate_pct first.
-- Hint:
--   Deduplicate order_items to DISTINCT (order_id, category) BEFORE
--   joining against a DISTINCT (order_id) CTE of ticketed orders.
-- ---------------------------------------------------------------------
-- Write your query below:
