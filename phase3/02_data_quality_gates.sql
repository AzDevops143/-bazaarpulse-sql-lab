-- =====================================================================
-- BazaarPulse Support Lab - Phase 3: Automated Data Quality Gates
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- Dialect: MySQL 8.0+
-- Returns structured pass/warn/fail gate counts in one single result set.
-- =====================================================================

USE bazaarpulse_lab;

SELECT gate_code, gate_name, severity, actual_count, expected_note, gate_status
FROM (
    -- -----------------------------------------------------------------
    -- HARD INVARIANTS (MUST ALWAYS BE 0)
    -- -----------------------------------------------------------------
    SELECT
        'DQ-01' AS gate_code,
        'Duplicate customer email_id' AS gate_name,
        'HARD_FAIL' AS severity,
        COUNT(*) - COUNT(DISTINCT email_id) AS actual_count,
        'Must be 0' AS expected_note,
        CASE WHEN COUNT(*) - COUNT(DISTINCT email_id) = 0 THEN 'PASS' ELSE 'FAIL' END AS gate_status
    FROM customers

    UNION ALL

    SELECT
        'DQ-02',
        'Order amount != SUM(order_items)',
        'HARD_FAIL',
        COUNT(*),
        'Must be 0',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
    FROM shop_orders o
    INNER JOIN (
        SELECT order_id, ROUND(SUM(quantity * unit_price_inr), 2) AS items_total
        FROM order_items
        GROUP BY order_id
    ) i ON o.order_id = i.order_id
    WHERE ABS(o.order_amount_inr - i.items_total) > 0.01

    UNION ALL

    SELECT
        'DQ-03',
        'Non-positive order_amount_inr (<= 0)',
        'HARD_FAIL',
        COUNT(*),
        'Must be 0',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
    FROM shop_orders
    WHERE order_amount_inr <= 0

    UNION ALL

    SELECT
        'DQ-04',
        'delivery_date earlier than order_date',
        'HARD_FAIL',
        COUNT(*),
        'Must be 0',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
    FROM shop_orders
    WHERE delivery_date IS NOT NULL
      AND delivery_date < order_date

    UNION ALL

    SELECT
        'DQ-05',
        'Ticket resolved_at earlier than created_at',
        'HARD_FAIL',
        COUNT(*),
        'Must be 0',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
    FROM helpdesk_tickets
    WHERE resolved_at IS NOT NULL
      AND resolved_at < created_at

    UNION ALL

    SELECT
        'DQ-06',
        'Ticket customer_id != order customer_id',
        'HARD_FAIL',
        COUNT(*),
        'Must be 0',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
    FROM helpdesk_tickets t
    INNER JOIN shop_orders o ON t.order_id = o.order_id
    WHERE t.customer_id <> o.customer_id

    UNION ALL

    -- -----------------------------------------------------------------
    -- OPERATIONAL WARNINGS (KNOWN DATA SIGNALS TO MONITOR)
    -- -----------------------------------------------------------------
    SELECT
        'DQ-07',
        'Customers with NULL phone_number',
        'WARN',
        COUNT(*),
        'Known gap: 110',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
    FROM customers
    WHERE phone_number IS NULL

    UNION ALL

    SELECT
        'DQ-08',
        'Orders with NULL delivery_date',
        'WARN',
        COUNT(*),
        'In-transit/cancelled: 1,444',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
    FROM shop_orders
    WHERE delivery_date IS NULL

    UNION ALL

    SELECT
        'DQ-09',
        'Rule-triggered reviews with NULL resolved_at',
        'WARN',
        COUNT(*),
        'Open SLA exposure: 607',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
    FROM ticket_qa_reviews r
    INNER JOIN helpdesk_tickets t ON r.ticket_id = t.ticket_id
    WHERE r.triggered_rule_id IS NOT NULL
      AND t.resolved_at IS NULL

    UNION ALL

    SELECT
        'DQ-10',
        'Ghost inactive policy fires (POL-010 active_flag=0)',
        'WARN',
        COUNT(*),
        'Known anomaly: 217',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
    FROM ticket_qa_reviews r
    INNER JOIN policy_rules p ON r.triggered_rule_id = p.rule_id
    WHERE p.active_flag = 0

    UNION ALL

    SELECT
        'DQ-11',
        'Pre-delivery first tickets (< 0 days from delivery)',
        'WARN',
        COUNT(*),
        'Known count: 802',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
    FROM (
        SELECT
            t.order_id,
            TIMESTAMPDIFF(MINUTE, CONCAT(o.delivery_date, ' 00:00:00'), t.created_at) / 1440.0 AS days_diff,
            ROW_NUMBER() OVER (PARTITION BY t.order_id ORDER BY t.created_at ASC, t.ticket_id ASC) AS rn
        FROM helpdesk_tickets t
        INNER JOIN shop_orders o ON t.order_id = o.order_id
        WHERE o.delivery_date IS NOT NULL
    ) ft
    WHERE rn = 1 AND days_diff < 0

    UNION ALL

    SELECT
        'DQ-12',
        'Extreme post-delivery outliers (> 365 days)',
        'WARN',
        COUNT(*),
        'Max outlier: 910.08d',
        CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
    FROM (
        SELECT
            t.order_id,
            TIMESTAMPDIFF(MINUTE, CONCAT(o.delivery_date, ' 00:00:00'), t.created_at) / 1440.0 AS days_diff,
            ROW_NUMBER() OVER (PARTITION BY t.order_id ORDER BY t.created_at ASC, t.ticket_id ASC) AS rn
        FROM helpdesk_tickets t
        INNER JOIN shop_orders o ON t.order_id = o.order_id
        WHERE o.delivery_date IS NOT NULL
    ) ft
    WHERE rn = 1 AND days_diff > 365
) gates
ORDER BY gate_code;
