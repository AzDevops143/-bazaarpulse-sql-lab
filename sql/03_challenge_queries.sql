-- =====================================================================
-- BazaarPulse Support Lab - 6 SQL Challenge Labs (Prompts Only)
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8
-- Compare your answers with sql/04_solutions.sql after attempting each!
-- =====================================================================

USE bazaarpulse_lab;

-- ---------------------------------------------------------------------
-- LAB 1: Live Queue Triage (Filtering + Sorting + Limiting)
-- Prompt:
--   Retrieve the 10 most recently created OPEN helpdesk tickets.
--   Return: ticket_id, order_id, channel, priority, created_at,
--           customer_message.
-- Hint:
--   Filter on ticket_status, sort newest-first on created_at with a
--   deterministic tie-breaker (, ticket_id DESC), and cap at 10.
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- LAB 2: Checkout Mix & Value (Grouping + Ranking)
-- Prompt:
--   Count orders by payment_method and rank the most-used method first.
--   Include total order value in INR (total_inr) for bonus insight.
-- Hint:
--   GROUP BY payment_method, use COUNT(*) and SUM(order_amount_inr).
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- LAB 3: High-Volume Defect Categories (Post-Aggregation Filtering)
-- Prompt:
--   Find defect_category values appearing more than 800 times in
--   defect_tags, sorted highest count first.
-- Hint:
--   Row-level filters belong in WHERE; aggregate filters belong in HAVING.
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- LAB 4: QA Reviewer Workload (Multiple Metrics & Distinct Grain)
-- Prompt:
--   For each reviewer_role in ticket_qa_reviews, show:
--     1. total review events (total_reviews)
--     2. distinct reviewed tickets (distinct_tickets)
--     3. average handling_minutes rounded to 2 decimal places
-- Hint:
--   Compare COUNT(*) against COUNT(DISTINCT ticket_id) to spot re-reviews.
-- ---------------------------------------------------------------------
-- Write your query below:



-- ---------------------------------------------------------------------
-- LAB 5: Policy Rule POL-007 Evidence Audit (Targeted Lookup + Count)
-- Prompt:
--   Part A: List review_id, ticket_id, decision, and reviewed_at for
--           every review event where triggered_rule_id = 'POL-007',
--           ordered newest first.
--   Part B: Write a companion query returning the total number of
--           POL-007 review events.
-- Hint:
--   Double-check the string literal 'POL-007' and ORDER BY reviewed_at DESC,
--   review_id DESC for deterministic tie-breaking.
-- ---------------------------------------------------------------------
-- Write your queries below:



-- ---------------------------------------------------------------------
-- LAB 6: Normalization Reasoning (No SQL Required!)
-- Prompt:
--   Explain in ONE crisp sentence why Lab 5's query on
--   ticket_qa_reviews cannot reveal the defect_category of those
--   flagged tickets without touching a second table (defect_tags).
-- Hint:
--   Think about table grain, normalized separation of concerns, and JOINs.
-- ---------------------------------------------------------------------
-- Write your one-sentence explanation as a SQL comment below:
