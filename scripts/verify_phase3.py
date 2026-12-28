#!/usr/bin/env python3
"""Verify BazaarPulse Support Lab Phase 3 SQL concepts and export exact outputs.

Tests in-memory SQLite (with indexes enabled) against data/*.csv:
- EXPLAIN QUERY PLAN: SCAN vs SEARCH ... USING INDEX / COVERING INDEX
- Full automated Data Quality Gate suite (DQ-01..DQ-12)
- FD3: WITH RECURSIVE 21-day December 2026 ticket calendar + M0..M3 cohorts
- FD4: JSON webhook reconciliation (json_extract on 8 synthetic webhooks)
- FD5: Exact Keyset vs OFFSET page-3 identity proof
- Stretch Drills P1-P3 exact checksums

Writes docs/phase3_verified_results.json without altering any CSV or Phase 1/2 SQL.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
PHASE3_DIR = ROOT / "phase3"

SQLITE_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE customers (
    customer_id  TEXT PRIMARY KEY,
    full_name    TEXT NOT NULL,
    email_id     TEXT NOT NULL UNIQUE,
    phone_number TEXT UNIQUE,
    city         TEXT NOT NULL,
    signup_date  TEXT NOT NULL,
    loyalty_tier TEXT NOT NULL,
    pwd_hash     TEXT NOT NULL
);

CREATE TABLE shop_orders (
    order_id         TEXT PRIMARY KEY,
    customer_id      TEXT NOT NULL REFERENCES customers(customer_id),
    order_date       TEXT NOT NULL,
    delivery_date    TEXT,
    order_status     TEXT NOT NULL,
    payment_method   TEXT NOT NULL,
    payment_status   TEXT NOT NULL,
    order_amount_inr REAL NOT NULL
);

CREATE TABLE order_items (
    order_item_id  TEXT PRIMARY KEY,
    order_id       TEXT NOT NULL REFERENCES shop_orders(order_id),
    product_name   TEXT NOT NULL,
    category       TEXT NOT NULL,
    quantity       INTEGER NOT NULL,
    unit_price_inr REAL NOT NULL
);

CREATE TABLE policy_rules (
    rule_id     TEXT PRIMARY KEY,
    rule_name   TEXT NOT NULL,
    severity    TEXT NOT NULL,
    sla_hours   INTEGER NOT NULL,
    active_flag INTEGER NOT NULL
);

CREATE TABLE helpdesk_tickets (
    ticket_id        TEXT PRIMARY KEY,
    order_id         TEXT NOT NULL REFERENCES shop_orders(order_id),
    customer_id      TEXT NOT NULL REFERENCES customers(customer_id),
    channel          TEXT NOT NULL,
    ticket_status    TEXT NOT NULL,
    priority         TEXT NOT NULL,
    customer_message TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    resolved_at      TEXT
);

CREATE TABLE defect_tags (
    tag_id          TEXT PRIMARY KEY,
    ticket_id       TEXT NOT NULL REFERENCES helpdesk_tickets(ticket_id),
    defect_category TEXT NOT NULL,
    detected_by     TEXT NOT NULL,
    logged_at       TEXT NOT NULL
);

CREATE TABLE ticket_qa_reviews (
    review_id         TEXT PRIMARY KEY,
    ticket_id         TEXT NOT NULL REFERENCES helpdesk_tickets(ticket_id),
    reviewer_role     TEXT NOT NULL,
    triggered_rule_id TEXT REFERENCES policy_rules(rule_id),
    decision          TEXT NOT NULL,
    handling_minutes  REAL NOT NULL,
    reviewed_at       TEXT NOT NULL
);

-- Tuning indexes mirroring phase3/01_indexes_explain.sql & OR->UNION ALL check
CREATE INDEX idx_orders_date_amt ON shop_orders (order_date, order_amount_inr);
CREATE INDEX idx_orders_payment_method ON shop_orders (payment_method);
CREATE INDEX idx_orders_status ON shop_orders (order_status);
CREATE INDEX idx_orders_cust_amt ON shop_orders (customer_id, order_amount_inr);
CREATE INDEX idx_cust_city_signup ON customers (city, signup_date);
CREATE INDEX idx_tkt_status_created_id ON helpdesk_tickets (ticket_status, created_at DESC, ticket_id DESC);
"""


def load_csv(conn: sqlite3.Connection, table: str, numeric_cols: dict[str, type]) -> int:
    csv_path = DATA_DIR / f"{table}.csv"
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames
        assert cols is not None
        placeholders = ", ".join("?" for _ in cols)
        sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
        batch = [
            tuple(
                None if row[c] == "" else (numeric_cols[c](row[c]) if c in numeric_cols else row[c])
                for c in cols
            )
            for row in reader
        ]
    conn.executemany(sql, batch)
    return len(batch)


def fetch_dicts(conn: sqlite3.Connection, query: str) -> list[dict]:
    cur = conn.execute(query)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def eqp(conn: sqlite3.Connection, query: str) -> list[str]:
    return [row[3] for row in conn.execute(f"EXPLAIN QUERY PLAN {query}").fetchall()]


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(":memory:")
    conn.executescript(SQLITE_SCHEMA)
    conn.execute("PRAGMA foreign_keys = ON;")

    counts = {
        "customers": load_csv(conn, "customers", {}),
        "shop_orders": load_csv(conn, "shop_orders", {"order_amount_inr": float}),
        "order_items": load_csv(conn, "order_items", {"quantity": int, "unit_price_inr": float}),
        "policy_rules": load_csv(conn, "policy_rules", {"sla_hours": int, "active_flag": int}),
        "helpdesk_tickets": load_csv(conn, "helpdesk_tickets", {}),
        "defect_tags": load_csv(conn, "defect_tags", {}),
        "ticket_qa_reviews": load_csv(conn, "ticket_qa_reviews", {"handling_minutes": float}),
    }
    assert sum(counts.values()) == 31012
    assert not conn.execute("PRAGMA foreign_key_check;").fetchall()

    # Check Phase 3 SQL scripts exist and prompts have zero SELECT spoilers
    for name in (
        "01_indexes_explain.sql",
        "02_data_quality_gates.sql",
        "03_transactions_locking.sql",
        "04_fire_drills_prompts.sql",
        "05_fire_drills_solutions.sql",
        "06_scd2_outbox_views.sql",
    ):
        assert (PHASE3_DIR / name).is_file(), f"Missing {name}"
    prompts_clean = "\n".join(
        line for line in (PHASE3_DIR / "04_fire_drills_prompts.sql").read_text(encoding="utf-8").splitlines()
        if not line.strip().startswith("--")
    )
    assert "SELECT " not in prompts_clean.upper(), "Unexpected SELECT spoiler in prompts!"

    # ------------------------------------------------------------------
    # 1. EXPLAIN QUERY PLAN: SCAN vs SEARCH / COVERING INDEX
    # ------------------------------------------------------------------
    plans = {
        "non_sargable_year_order_date": eqp(
            conn,
            "SELECT COUNT(*), SUM(order_amount_inr) FROM shop_orders WHERE strftime('%Y', order_date) = '2026'",
        ),
        "sargable_range_order_date": eqp(
            conn,
            "SELECT COUNT(*), SUM(order_amount_inr) FROM shop_orders WHERE order_date >= '2026-01-01' AND order_date < '2027-01-01'",
        ),
        "non_sargable_lower_email": eqp(
            conn,
            "SELECT customer_id, full_name FROM customers WHERE LOWER(email_id) = 'kishore.lobo.0001@bazaarmail.in'",
        ),
        "sargable_direct_email": eqp(
            conn,
            "SELECT customer_id, full_name FROM customers WHERE email_id = 'kishore.lobo.0001@bazaarmail.in'",
        ),
        "leading_wildcard_like": eqp(
            conn,
            "SELECT ticket_id FROM helpdesk_tickets WHERE customer_message LIKE '%UPI%'",
        ),
        "leftmost_prefix_with_city": eqp(
            conn,
            "SELECT customer_id FROM customers WHERE city = 'Bengaluru' AND signup_date >= '2025-01-01'",
        ),
        "leftmost_prefix_missing_city": eqp(
            conn,
            "SELECT customer_id FROM customers WHERE signup_date >= '2025-01-01'",
        ),
        "covering_open_queue": eqp(
            conn,
            "SELECT ticket_id, created_at FROM helpdesk_tickets WHERE ticket_status = 'OPEN' ORDER BY created_at DESC, ticket_id DESC LIMIT 10",
        ),
        "or_unindexed_vs_union_all_or": eqp(
            conn,
            "SELECT order_id FROM shop_orders WHERE payment_method = 'UPI' OR order_status = 'RETURNED'",
        ),
        "or_unindexed_vs_union_all_union": eqp(
            conn,
            "SELECT order_id FROM shop_orders WHERE payment_method = 'UPI' UNION ALL SELECT order_id FROM shop_orders WHERE order_status = 'RETURNED' AND payment_method <> 'UPI'",
        ),
        "fd8_correlated_subquery": eqp(
            conn,
            "SELECT o.order_id FROM shop_orders o WHERE o.order_amount_inr > (SELECT AVG(o2.order_amount_inr) FROM shop_orders o2 WHERE o2.customer_id = o.customer_id)",
        ),
        "fd8_window_rewrite": eqp(
            conn,
            "WITH x AS (SELECT order_id, order_amount_inr, AVG(order_amount_inr) OVER (PARTITION BY customer_id) AS a FROM shop_orders) SELECT order_id FROM x WHERE order_amount_inr > a",
        ),
    }
    assert any("SCAN" in s for s in plans["non_sargable_year_order_date"])
    assert any("USING COVERING INDEX" in s for s in plans["sargable_range_order_date"])
    assert any("USING COVERING INDEX" in s for s in plans["covering_open_queue"])
    assert any("SCAN" in s for s in plans["leftmost_prefix_missing_city"])
    assert any("USING COVERING INDEX" in s or "USING INDEX" in s for s in plans["leftmost_prefix_with_city"])

    fd1_2026 = fetch_dicts(conn, """
        SELECT COUNT(*) AS orders_2026, ROUND(SUM(order_amount_inr), 2) AS revenue_2026_inr
        FROM shop_orders
        WHERE order_date >= '2026-01-01' AND order_date < '2027-01-01'
    """)[0]
    assert fd1_2026["orders_2026"] == 2451

    # ------------------------------------------------------------------
    # 2. Data Quality Gates (DQ-01..DQ-12)
    # ------------------------------------------------------------------
    dq_gates = fetch_dicts(conn, """
        SELECT 'DQ-01' AS gate_code, 'Duplicate customer email_id' AS gate_name, 'HARD_FAIL' AS severity,
               COUNT(*) - COUNT(DISTINCT email_id) AS actual_count,
               CASE WHEN COUNT(*) - COUNT(DISTINCT email_id) = 0 THEN 'PASS' ELSE 'FAIL' END AS status
        FROM customers
        UNION ALL
        SELECT 'DQ-02', 'Order amount != SUM(order_items)', 'HARD_FAIL', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
        FROM shop_orders o
        JOIN (SELECT order_id, ROUND(SUM(quantity * unit_price_inr), 2) AS s FROM order_items GROUP BY order_id) i
          ON o.order_id = i.order_id
        WHERE ABS(o.order_amount_inr - i.s) > 0.01
        UNION ALL
        SELECT 'DQ-03', 'Non-positive order_amount_inr (<= 0)', 'HARD_FAIL', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
        FROM shop_orders WHERE order_amount_inr <= 0
        UNION ALL
        SELECT 'DQ-04', 'delivery_date < order_date', 'HARD_FAIL', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
        FROM shop_orders WHERE delivery_date IS NOT NULL AND delivery_date < order_date
        UNION ALL
        SELECT 'DQ-05', 'resolved_at < created_at', 'HARD_FAIL', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
        FROM helpdesk_tickets WHERE resolved_at IS NOT NULL AND resolved_at < created_at
        UNION ALL
        SELECT 'DQ-06', 'ticket.customer_id != order.customer_id', 'HARD_FAIL', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END
        FROM helpdesk_tickets t JOIN shop_orders o ON t.order_id = o.order_id
        WHERE t.customer_id <> o.customer_id
        UNION ALL
        SELECT 'DQ-07', 'Customers with NULL phone_number', 'WARN', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
        FROM customers WHERE phone_number IS NULL
        UNION ALL
        SELECT 'DQ-08', 'Orders with NULL delivery_date', 'WARN', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
        FROM shop_orders WHERE delivery_date IS NULL
        UNION ALL
        SELECT 'DQ-09', 'Rule-triggered reviews with NULL resolved_at', 'WARN', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
        FROM ticket_qa_reviews r JOIN helpdesk_tickets t ON r.ticket_id = t.ticket_id
        WHERE r.triggered_rule_id IS NOT NULL AND t.resolved_at IS NULL
        UNION ALL
        SELECT 'DQ-10', 'Ghost inactive policy fires (POL-010)', 'WARN', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
        FROM ticket_qa_reviews r JOIN policy_rules p ON r.triggered_rule_id = p.rule_id
        WHERE p.active_flag = 0
        UNION ALL
        SELECT 'DQ-11', 'Pre-delivery first tickets (< 0d)', 'WARN', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
        FROM (
            SELECT julianday(t.created_at) - julianday(o.delivery_date || ' 00:00:00') AS d,
                   ROW_NUMBER() OVER (PARTITION BY t.order_id ORDER BY t.created_at, t.ticket_id) AS rn
            FROM helpdesk_tickets t JOIN shop_orders o ON t.order_id = o.order_id
            WHERE o.delivery_date IS NOT NULL
        ) WHERE rn = 1 AND d < 0
        UNION ALL
        SELECT 'DQ-12', 'Extreme post-delivery outliers (> 365d)', 'WARN', COUNT(*),
               CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END
        FROM (
            SELECT julianday(t.created_at) - julianday(o.delivery_date || ' 00:00:00') AS d,
                   ROW_NUMBER() OVER (PARTITION BY t.order_id ORDER BY t.created_at, t.ticket_id) AS rn
            FROM helpdesk_tickets t JOIN shop_orders o ON t.order_id = o.order_id
            WHERE o.delivery_date IS NOT NULL
        ) WHERE rn = 1 AND d > 365
    """)
    assert all(g["actual_count"] == 0 for g in dq_gates if g["severity"] == "HARD_FAIL")
    gate_map = {g["gate_code"]: g["actual_count"] for g in dq_gates}
    assert gate_map["DQ-07"] == 110
    assert gate_map["DQ-08"] == 1444
    assert gate_map["DQ-09"] == 607
    assert gate_map["DQ-10"] == 217
    assert gate_map["DQ-11"] == 802

    max_outlier_days = round(conn.execute("""
        SELECT MAX(d) FROM (
            SELECT julianday(t.created_at) - julianday(o.delivery_date || ' 00:00:00') AS d,
                   ROW_NUMBER() OVER (PARTITION BY t.order_id ORDER BY t.created_at, t.ticket_id) AS rn
            FROM helpdesk_tickets t JOIN shop_orders o ON t.order_id = o.order_id
            WHERE o.delivery_date IS NOT NULL
        ) WHERE rn = 1
    """).fetchone()[0], 2)
    assert max_outlier_days == 910.08

    # ------------------------------------------------------------------
    # 3. FD3: WITH RECURSIVE 21-Day Calendar + M0..M3 Cohort Matrix
    # ------------------------------------------------------------------
    calendar_dec2026 = fetch_dicts(conn, """
        WITH RECURSIVE cal(dt) AS (
            SELECT '2026-12-01'
            UNION ALL
            SELECT date(dt, '+1 day') FROM cal WHERE dt < '2026-12-21'
        )
        SELECT c.dt AS ticket_date, COUNT(t.ticket_id) AS ticket_cnt
        FROM cal c
        LEFT JOIN helpdesk_tickets t
          ON t.created_at >= c.dt || ' 00:00:00'
         AND t.created_at <  date(c.dt, '+1 day') || ' 00:00:00'
        GROUP BY c.dt
        ORDER BY c.dt ASC
    """)
    zero_ticket_days = [r["ticket_date"] for r in calendar_dec2026 if r["ticket_cnt"] == 0]
    assert len(calendar_dec2026) == 21
    assert len(zero_ticket_days) == 4

    cohort_matrix = fetch_dicts(conn, """
        WITH first_ord AS (
            SELECT customer_id, MIN(substr(order_date, 1, 7)) AS cohort_ym
            FROM shop_orders
            GROUP BY customer_id
        ),
        ord_offsets AS (
            SELECT f.cohort_ym, o.customer_id,
                   (CAST(substr(o.order_date, 1, 4) AS INTEGER) - CAST(substr(f.cohort_ym, 1, 4) AS INTEGER)) * 12
                   + (CAST(substr(o.order_date, 6, 2) AS INTEGER) - CAST(substr(f.cohort_ym, 6, 2) AS INTEGER)) AS m_offset
            FROM first_ord f
            JOIN shop_orders o ON f.customer_id = o.customer_id
            WHERE f.cohort_ym BETWEEN '2024-01' AND '2024-06'
        )
        SELECT cohort_ym,
               COUNT(DISTINCT CASE WHEN m_offset = 0 THEN customer_id END) AS m0_customers,
               COUNT(DISTINCT CASE WHEN m_offset = 1 THEN customer_id END) AS m1_customers,
               ROUND(100.0 * COUNT(DISTINCT CASE WHEN m_offset = 1 THEN customer_id END)
                     / COUNT(DISTINCT CASE WHEN m_offset = 0 THEN customer_id END), 1) AS m1_pct,
               COUNT(DISTINCT CASE WHEN m_offset = 2 THEN customer_id END) AS m2_customers,
               ROUND(100.0 * COUNT(DISTINCT CASE WHEN m_offset = 2 THEN customer_id END)
                     / COUNT(DISTINCT CASE WHEN m_offset = 0 THEN customer_id END), 1) AS m2_pct,
               COUNT(DISTINCT CASE WHEN m_offset = 3 THEN customer_id END) AS m3_customers,
               ROUND(100.0 * COUNT(DISTINCT CASE WHEN m_offset = 3 THEN customer_id END)
                     / COUNT(DISTINCT CASE WHEN m_offset = 0 THEN customer_id END), 1) AS m3_pct
        FROM ord_offsets
        GROUP BY cohort_ym
        ORDER BY cohort_ym ASC
    """)

    # ------------------------------------------------------------------
    # 4. FD4: Razorpay/UPI JSON Webhook Reconciliation (8 Synthetic Rows)
    # ------------------------------------------------------------------
    conn.execute("""
        CREATE TABLE payment_webhooks (
            webhook_id INTEGER PRIMARY KEY AUTOINCREMENT,
            raw_payload TEXT NOT NULL
        )
    """)
    sample_webhooks = [
        {"event": "payment.captured", "payment_id": "pay_BP0001", "order_id": "ORD-000001", "amount_paise": 96900, "method": "upi", "status": "captured"},
        {"event": "payment.captured", "payment_id": "pay_BP0002", "order_id": "ORD-000002", "amount_paise": 380700, "method": "card", "status": "captured"},
        {"event": "payment.captured", "payment_id": "pay_BP0003", "order_id": "ORD-000003", "amount_paise": 261800, "method": "upi", "status": "captured"},
        {"event": "payment.captured", "payment_id": "pay_BP0004", "order_id": "ORD-000004", "amount_paise": 584700, "method": "upi", "status": "captured"},
        # Intentional Rs 100 mismatch (short capture)
        {"event": "payment.captured", "payment_id": "pay_BP0005", "order_id": "ORD-000005", "amount_paise": 177900, "method": "upi", "status": "captured"},
        # Matched showcase order
        {"event": "payment.captured", "payment_id": "pay_BP3254", "order_id": "ORD-003254", "amount_paise": 689800, "method": "card", "status": "captured"},
        # Failed payment webhook
        {"event": "payment.failed", "payment_id": "pay_BP0012", "order_id": "ORD-000012", "amount_paise": 149900, "method": "upi", "status": "failed"},
        # Orphan webhook (order missing in shop_orders)
        {"event": "payment.captured", "payment_id": "pay_BP9999", "order_id": "ORD-999999", "amount_paise": 250000, "method": "upi", "status": "captured"},
    ]
    conn.executemany(
        "INSERT INTO payment_webhooks (raw_payload) VALUES (?)",
        [(json.dumps(w),) for w in sample_webhooks],
    )
    fd4_recon = fetch_dicts(conn, """
        SELECT json_extract(w.raw_payload, '$.order_id') AS order_id,
               json_extract(w.raw_payload, '$.payment_id') AS payment_id,
               json_extract(w.raw_payload, '$.method') AS method,
               json_extract(w.raw_payload, '$.status') AS webhook_status,
               ROUND(CAST(json_extract(w.raw_payload, '$.amount_paise') AS REAL) / 100.0, 2) AS webhook_inr,
               o.order_amount_inr AS order_inr,
               CASE
                   WHEN o.order_id IS NULL THEN 'MISSING_ORDER'
                   WHEN json_extract(w.raw_payload, '$.status') = 'failed' THEN 'FAILED_PAYMENT'
                   WHEN ABS((CAST(json_extract(w.raw_payload, '$.amount_paise') AS REAL) / 100.0)
                            - o.order_amount_inr) > 0.01 THEN 'AMOUNT_MISMATCH'
                   ELSE 'MATCHED'
               END AS recon_status
        FROM payment_webhooks w
        LEFT JOIN shop_orders o
          ON json_extract(w.raw_payload, '$.order_id') = o.order_id
        ORDER BY w.webhook_id ASC
    """)
    recon_counts = {}
    for row in fd4_recon:
        recon_counts[row["recon_status"]] = recon_counts.get(row["recon_status"], 0) + 1
    assert recon_counts == {"MATCHED": 5, "AMOUNT_MISMATCH": 1, "FAILED_PAYMENT": 1, "MISSING_ORDER": 1}

    # ------------------------------------------------------------------
    # 5. FD5: Exact Keyset vs OFFSET (Page 3 = rows 21..30)
    # ------------------------------------------------------------------
    offset_page3 = fetch_dicts(conn, """
        SELECT ticket_id, order_id, channel, priority, created_at
        FROM helpdesk_tickets
        WHERE ticket_status = 'OPEN'
        ORDER BY created_at DESC, ticket_id DESC
        LIMIT 10 OFFSET 20
    """)
    cursor_row20 = fetch_dicts(conn, """
        SELECT ticket_id, created_at
        FROM helpdesk_tickets
        WHERE ticket_status = 'OPEN'
        ORDER BY created_at DESC, ticket_id DESC
        LIMIT 1 OFFSET 19
    """)[0]
    cur = conn.execute(
        """
        SELECT ticket_id, order_id, channel, priority, created_at
        FROM helpdesk_tickets
        WHERE ticket_status = 'OPEN'
          AND (created_at < ? OR (created_at = ? AND ticket_id < ?))
        ORDER BY created_at DESC, ticket_id DESC
        LIMIT 10
        """,
        (cursor_row20["created_at"], cursor_row20["created_at"], cursor_row20["ticket_id"]),
    )
    keyset_page3 = [dict(zip([d[0] for d in cur.description], r)) for r in cur.fetchall()]
    assert offset_page3 == keyset_page3 and len(keyset_page3) == 10

    # ------------------------------------------------------------------
    # 5B. FD6: SCD Type 2 Point-in-Time Loyalty Tier Join
    # ------------------------------------------------------------------
    conn.execute("""
        CREATE TABLE customer_tier_history (
            history_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id  TEXT NOT NULL REFERENCES customers(customer_id),
            loyalty_tier TEXT NOT NULL,
            valid_from   TEXT NOT NULL,
            valid_to     TEXT,
            is_current   INTEGER NOT NULL
        )
    """)
    conn.executemany(
        "INSERT INTO customer_tier_history (customer_id, loyalty_tier, valid_from, valid_to, is_current) VALUES (?, ?, ?, ?, ?)",
        [
            ("CUST-00718", "Gold", "2023-05-08", "2025-10-01", 0),
            ("CUST-00718", "Platinum", "2025-10-01", None, 1),
            ("CUST-01893", "Silver", "2025-03-28", "2026-01-01", 0),
            ("CUST-01893", "Gold", "2026-01-01", None, 1),
        ],
    )
    fd6_scd2_rows = fetch_dicts(conn, """
        SELECT o.order_id, o.customer_id, o.order_date, o.order_amount_inr,
               c.loyalty_tier AS current_tier_snapshot,
               h.loyalty_tier AS tier_at_checkout_scd2
        FROM shop_orders o
        INNER JOIN customers c ON o.customer_id = c.customer_id
        INNER JOIN customer_tier_history h
          ON o.customer_id = h.customer_id
         AND o.order_date >= h.valid_from
         AND (h.valid_to IS NULL OR o.order_date < h.valid_to)
        WHERE o.customer_id IN ('CUST-00718', 'CUST-01893')
        ORDER BY o.customer_id ASC, o.order_date ASC, o.order_id ASC
    """)
    ord_3254_scd2 = next(r for r in fd6_scd2_rows if r["order_id"] == "ORD-003254")
    assert ord_3254_scd2["current_tier_snapshot"] == "Platinum"
    assert ord_3254_scd2["tier_at_checkout_scd2"] == "Gold"
    assert len(fd6_scd2_rows) == 13

    # ------------------------------------------------------------------
    # 5C. FD8: Correlated Subquery vs Single-Pass Window Rewrite
    # ------------------------------------------------------------------
    fd8_window_summary = fetch_dicts(conn, """
        WITH order_with_cust_avg AS (
            SELECT order_id, customer_id, order_date, order_amount_inr,
                   AVG(order_amount_inr) OVER (PARTITION BY customer_id) AS customer_avg_inr
            FROM shop_orders
        )
        SELECT COUNT(*) AS above_avg_order_count,
               ROUND(SUM(order_amount_inr), 2) AS above_avg_total_inr
        FROM order_with_cust_avg
        WHERE order_amount_inr > customer_avg_inr
    """)[0]
    fd8_correlated_summary = fetch_dicts(conn, """
        SELECT COUNT(*) AS above_avg_order_count,
               ROUND(SUM(o.order_amount_inr), 2) AS above_avg_total_inr
        FROM shop_orders o
        WHERE o.order_amount_inr > (
            SELECT AVG(o2.order_amount_inr)
            FROM shop_orders o2
            WHERE o2.customer_id = o.customer_id
        )
    """)[0]
    assert fd8_window_summary == fd8_correlated_summary
    fd8_top5 = fetch_dicts(conn, """
        WITH order_with_cust_avg AS (
            SELECT order_id, customer_id, order_date, order_amount_inr,
                   ROUND(AVG(order_amount_inr) OVER (PARTITION BY customer_id), 2) AS customer_avg_inr
            FROM shop_orders
        )
        SELECT order_id, customer_id, order_date, order_amount_inr, customer_avg_inr,
               ROUND(order_amount_inr - customer_avg_inr, 2) AS delta_above_avg_inr
        FROM order_with_cust_avg
        WHERE order_amount_inr > customer_avg_inr
        ORDER BY delta_above_avg_inr DESC, order_id ASC
        LIMIT 5
    """)

    # OR vs UNION ALL count equality proof
    or_count = conn.execute(
        "SELECT COUNT(*) FROM shop_orders WHERE payment_method = 'UPI' OR order_status = 'RETURNED'"
    ).fetchone()[0]
    union_all_count = conn.execute(
        "SELECT COUNT(*) FROM (SELECT order_id FROM shop_orders WHERE payment_method = 'UPI' "
        "UNION ALL SELECT order_id FROM shop_orders WHERE order_status = 'RETURNED' AND payment_method <> 'UPI')"
    ).fetchone()[0]
    assert or_count == union_all_count

    # ------------------------------------------------------------------
    # 6. Staff Stretch Drills (P1-P3)
    # ------------------------------------------------------------------
    p1_retained_25_26 = conn.execute("""
        SELECT COUNT(*) FROM (
            SELECT customer_id
            FROM shop_orders
            WHERE order_date >= '2025-01-01' AND order_date < '2027-01-01'
            GROUP BY customer_id
            HAVING SUM(CASE WHEN order_date < '2026-01-01' THEN 1 ELSE 0 END) > 0
               AND SUM(CASE WHEN order_date >= '2026-01-01' THEN 1 ELSE 0 END) > 0
        )
    """).fetchone()[0]

    p2_same_day_dups = fetch_dicts(conn, """
        WITH dup_pairs AS (
            SELECT customer_id, order_date, COUNT(*) AS orders_that_day,
                   ROUND(SUM(order_amount_inr), 2) AS day_inr
            FROM shop_orders
            GROUP BY customer_id, order_date
            HAVING COUNT(*) > 1
        )
        SELECT COUNT(*) AS pair_count,
               SUM(orders_that_day) AS total_orders,
               ROUND(SUM(day_inr), 2) AS total_inr
        FROM dup_pairs
    """)[0]

    p2_same_day_rows = fetch_dicts(conn, """
        SELECT customer_id, order_date, COUNT(*) AS orders_that_day,
               ROUND(SUM(order_amount_inr), 2) AS day_inr
        FROM shop_orders
        GROUP BY customer_id, order_date
        HAVING COUNT(*) > 1
        ORDER BY order_date ASC, customer_id ASC
    """)
    p1_sample_top5 = fetch_dicts(conn, """
        SELECT customer_id,
               SUM(CASE WHEN order_date < '2026-01-01' THEN 1 ELSE 0 END) AS orders_2025,
               SUM(CASE WHEN order_date >= '2026-01-01' THEN 1 ELSE 0 END) AS orders_2026
        FROM shop_orders
        WHERE order_date >= '2025-01-01' AND order_date < '2027-01-01'
        GROUP BY customer_id
        HAVING orders_2025 > 0 AND orders_2026 > 0
        ORDER BY (orders_2025 + orders_2026) DESC, customer_id ASC
        LIMIT 5
    """)
    p3_silent_dates = [r["ticket_date"] for r in calendar_dec2026 if r["ticket_cnt"] == 0]

    payload = {
        "dataset_name": "BazaarPulse Support Lab — Phase 3",
        "repo_url": "https://github.com/AzDevops143/-bazaarpulse-sql-lab",
        "seed": 20261227,
        "table_row_counts": counts,
        "explain_query_plans_sqlite": plans,
        "or_vs_union_all_row_count": or_count,
        "fd1_2026_ytd": fd1_2026,
        "data_quality_gates": {
            "gates": dq_gates,
            "hard_fail_violations": 0,
            "max_post_delivery_outlier_days": max_outlier_days,
        },
        "fd3_calendar_and_cohorts": {
            "calendar_range": "2026-12-01..2026-12-21",
            "total_days": len(calendar_dec2026),
            "active_days": len(calendar_dec2026) - len(zero_ticket_days),
            "zero_ticket_days_count": len(zero_ticket_days),
            "zero_ticket_dates": zero_ticket_days,
            "total_tickets_in_window": sum(r["ticket_cnt"] for r in calendar_dec2026),
            "daily_series": calendar_dec2026,
            "cohort_retention_2024_h1": cohort_matrix,
        },
        "fd4_json_webhook_recon": {
            "webhook_count": len(fd4_recon),
            "status_counts": recon_counts,
            "rows": fd4_recon,
        },
        "fd5_keyset_vs_offset": {
            "cursor_row_20": cursor_row20,
            "page3_exact_match": offset_page3 == keyset_page3,
            "page3_rows": keyset_page3,
        },
        "fd6_scd2_point_in_time": {
            "row_count": len(fd6_scd2_rows),
            "ord_003254_check": ord_3254_scd2,
            "rows": fd6_scd2_rows,
        },
        "fd8_window_vs_correlated": {
            "summary": fd8_window_summary,
            "matches_correlated": fd8_window_summary == fd8_correlated_summary,
            "top5_above_customer_avg": fd8_top5,
        },
        "stretch_drills": {
            "P1_retained_2025_2026_customers": p1_retained_25_26,
            "P1_top5_sample": p1_sample_top5,
            "P2_same_day_repeat_orders": p2_same_day_dups,
            "P2_full_rows": p2_same_day_rows,
            "P3_silent_dates_dec_2026": p3_silent_dates,
        },
    }

    out_path = DOCS_DIR / "phase3_verified_results.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"All Phase 3 checks passed! Wrote {out_path} ({out_path.stat().st_size:,} bytes)")
    print(f"FD1: 2026 YTD = {fd1_2026['orders_2026']} orders / Rs {fd1_2026['revenue_2026_inr']:,.2f}")
    print(f"DQ: 0 hard-fail violations; WARN gates = {[(g['gate_code'], g['actual_count']) for g in dq_gates if g['severity'] == 'WARN']}; max_outlier={max_outlier_days}d")
    print(f"FD3: {len(zero_ticket_days)}/21 zero-ticket days {zero_ticket_days}; total={sum(r['ticket_cnt'] for r in calendar_dec2026)} tickets")
    print(f"FD4: {recon_counts}")
    print(f"FD5: page 3 exact match = {offset_page3 == keyset_page3}, cursor={cursor_row20}")
    print(f"FD6: {len(fd6_scd2_rows)} SCD2 rows; ORD-003254 current={ord_3254_scd2['current_tier_snapshot']} vs checkout={ord_3254_scd2['tier_at_checkout_scd2']}")
    print(f"FD8: {fd8_window_summary}, top1={fd8_top5[0]}")
    print(f"OR vs UNION ALL count: {or_count}")
    print(f"P1={p1_retained_25_26}, P2={p2_same_day_dups}, P3={p3_silent_dates}")


if __name__ == "__main__":
    main()
