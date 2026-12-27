#!/usr/bin/env python3
"""Verify BazaarPulse Support Lab Phase 2 SQL queries and export exact outputs.

Loads data/*.csv into an in-memory SQLite database (with foreign_keys = ON),
executes all Chapter 1-3 Phase 2 examples, all 5 Brutal FDE War Rooms (plus
naive buggy comparison queries), and Senior Stretch Cases W1-W3, checks basic
MySQL 8 SQL hygiene on phase2/*.sql, and writes docs/phase2_verified_results.json.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
PHASE2_DIR = ROOT / "phase2"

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

    # Check Phase 2 SQL files exist and use clean MySQL 8 constructs
    prompts_sql = (PHASE2_DIR / "01_war_room_prompts.sql").read_text(encoding="utf-8")
    solutions_sql = (PHASE2_DIR / "02_war_room_solutions.sql").read_text(encoding="utf-8")
    for kw in ("WITH ", "INNER JOIN", "LEFT JOIN", "CASE WHEN", "ROW_NUMBER()", "RANK()", "DENSE_RANK()", "LAG(", "SUM(", "OVER (", "TIMESTAMPDIFF(", "DATEDIFF(", "EXISTS ("):
        assert kw in solutions_sql, f"Missing expected MySQL 8 construct {kw!r} in 02_war_room_solutions.sql"
    assert "SELECT " not in prompts_sql.replace("--", ""), "Unexpected SQL spoiler in prompts"

    # ------------------------------------------------------------------
    # Ch 1: JOIN & Fan-Out Examples
    # ------------------------------------------------------------------
    inner_join_rows = conn.execute("""
        SELECT COUNT(*) FROM shop_orders o
        INNER JOIN customers c ON o.customer_id = c.customer_id
    """).fetchone()[0]
    zero_order_customers_count = conn.execute("""
        SELECT COUNT(*) FROM customers c
        LEFT JOIN shop_orders o ON c.customer_id = o.customer_id
        WHERE o.order_id IS NULL
    """).fetchone()[0]
    zero_order_customers_sample = fetch_dicts(conn, """
        SELECT c.customer_id, c.full_name, c.city, c.loyalty_tier, c.signup_date
        FROM customers c
        LEFT JOIN shop_orders o ON c.customer_id = o.customer_id
        WHERE o.order_id IS NULL
        ORDER BY c.customer_id
        LIMIT 8
    """)
    assert inner_join_rows == 6000
    assert zero_order_customers_count == 150

    pol007_fanout = fetch_dicts(conn, """
        SELECT COUNT(*) AS raw_join_rows,
               COUNT(DISTINCT r.review_id) AS distinct_reviews,
               COUNT(DISTINCT r.ticket_id) AS distinct_tickets
        FROM ticket_qa_reviews r
        INNER JOIN defect_tags d ON r.ticket_id = d.ticket_id
        WHERE r.triggered_rule_id = 'POL-007'
    """)[0]
    pol007_by_defect = fetch_dicts(conn, """
        SELECT d.defect_category,
               COUNT(*) AS raw_join_rows,
               COUNT(DISTINCT r.review_id) AS distinct_reviews,
               COUNT(DISTINCT r.ticket_id) AS distinct_tickets
        FROM ticket_qa_reviews r
        INNER JOIN defect_tags d ON r.ticket_id = d.ticket_id
        WHERE r.triggered_rule_id = 'POL-007'
        GROUP BY d.defect_category
        ORDER BY raw_join_rows DESC, d.defect_category ASC
    """)
    assert pol007_fanout == {"raw_join_rows": 200, "distinct_reviews": 152, "distinct_tickets": 148}
    assert pol007_by_defect[0]["defect_category"] == "DAMAGED_ITEM"
    assert pol007_by_defect[0]["raw_join_rows"] == 54
    assert pol007_by_defect[0]["distinct_tickets"] == 49

    # ------------------------------------------------------------------
    # Ch 2: CTE & CASE WHEN — City-Wise Refund & Cancellation Rate
    # ------------------------------------------------------------------
    city_rates = fetch_dicts(conn, """
        SELECT c.city,
               COUNT(o.order_id) AS total_orders,
               SUM(CASE WHEN o.order_status = 'DELIVERED' THEN 1 ELSE 0 END) AS delivered_cnt,
               SUM(CASE WHEN o.order_status = 'RETURNED'  THEN 1 ELSE 0 END) AS returned_cnt,
               SUM(CASE WHEN o.order_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_cnt,
               ROUND(100.0 * SUM(CASE WHEN o.order_status = 'RETURNED' THEN 1 ELSE 0 END)
                     / COUNT(o.order_id), 2) AS return_rate_pct,
               ROUND(100.0 * SUM(CASE WHEN o.order_status = 'CANCELLED' THEN 1 ELSE 0 END)
                     / COUNT(o.order_id), 2) AS cancel_rate_pct
        FROM customers c
        INNER JOIN shop_orders o ON c.customer_id = o.customer_id
        GROUP BY c.city
        ORDER BY return_rate_pct DESC, total_orders DESC
    """)

    # ------------------------------------------------------------------
    # Ch 3: Window Function Examples
    # ------------------------------------------------------------------
    top2_per_tier = fetch_dicts(conn, """
        WITH ranked_orders AS (
            SELECT c.loyalty_tier, o.order_id, c.customer_id, c.city, o.order_amount_inr,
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
        ORDER BY loyalty_tier ASC, rn ASC
    """)
    rank_tie_example = fetch_dicts(conn, """
        WITH cust_order_counts AS (
            SELECT c.customer_id, c.full_name, c.city, COUNT(o.order_id) AS order_count
            FROM customers c
            INNER JOIN shop_orders o ON c.customer_id = o.customer_id
            GROUP BY c.customer_id, c.full_name, c.city
        )
        SELECT customer_id, full_name, city, order_count,
               ROW_NUMBER() OVER (ORDER BY order_count DESC, customer_id ASC) AS row_num,
               RANK()       OVER (ORDER BY order_count DESC)                  AS rnk,
               DENSE_RANK() OVER (ORDER BY order_count DESC)                  AS dense_rnk
        FROM cust_order_counts
        ORDER BY order_count DESC, customer_id ASC
        LIMIT 10
    """)
    mom_lag_2026 = fetch_dicts(conn, """
        WITH monthly_rev AS (
            SELECT substr(order_date, 1, 7) AS ym,
                   COUNT(*) AS order_count,
                   ROUND(SUM(order_amount_inr), 2) AS revenue_inr
            FROM shop_orders
            WHERE order_date >= '2026-06-01'
            GROUP BY substr(order_date, 1, 7)
        )
        SELECT ym, order_count, revenue_inr,
               LAG(revenue_inr) OVER (ORDER BY ym ASC) AS prev_month_inr,
               ROUND(revenue_inr - LAG(revenue_inr) OVER (ORDER BY ym ASC), 2) AS mom_delta_inr,
               ROUND(100.0 * (revenue_inr - LAG(revenue_inr) OVER (ORDER BY ym ASC))
                     / NULLIF(LAG(revenue_inr) OVER (ORDER BY ym ASC), 0), 2) AS mom_pct
        FROM monthly_rev
        ORDER BY ym ASC
    """)

    # ------------------------------------------------------------------
    # War Room 1: Phantom Revenue Double-Counting (RETURNED Orders)
    # ------------------------------------------------------------------
    wr1_all_returned = fetch_dicts(conn, """
        SELECT COUNT(*) AS all_returned_orders,
               ROUND(SUM(order_amount_inr), 2) AS all_returned_inr
        FROM shop_orders
        WHERE order_status = 'RETURNED'
    """)[0]
    wr1_naive = fetch_dicts(conn, """
        SELECT COUNT(*) AS naive_joined_rows,
               ROUND(SUM(o.order_amount_inr), 2) AS naive_inflated_inr
        FROM shop_orders o
        INNER JOIN helpdesk_tickets t ON o.order_id = t.order_id
        INNER JOIN defect_tags d ON t.ticket_id = d.ticket_id
        WHERE o.order_status = 'RETURNED'
    """)[0]
    wr1_dedup = fetch_dicts(conn, """
        WITH returned_ticketed_orders AS (
            SELECT DISTINCT o.order_id, o.order_amount_inr
            FROM shop_orders o
            INNER JOIN helpdesk_tickets t ON o.order_id = t.order_id
            WHERE o.order_status = 'RETURNED'
        )
        SELECT COUNT(*) AS unique_returned_ticketed_orders,
               ROUND(SUM(order_amount_inr), 2) AS true_returned_inr
        FROM returned_ticketed_orders
    """)[0]
    wr1_by_category = fetch_dicts(conn, """
        WITH order_defect_grain AS (
            SELECT DISTINCT o.order_id, o.order_amount_inr, d.defect_category
            FROM shop_orders o
            INNER JOIN helpdesk_tickets t ON o.order_id = t.order_id
            INNER JOIN defect_tags d ON t.ticket_id = d.ticket_id
            WHERE o.order_status = 'RETURNED'
        )
        SELECT defect_category,
               COUNT(*) AS distinct_returned_orders,
               ROUND(SUM(order_amount_inr), 2) AS order_inr_exposed
        FROM order_defect_grain
        GROUP BY defect_category
        ORDER BY order_inr_exposed DESC, defect_category ASC
    """)
    wr1_inflation = round(wr1_naive["naive_inflated_inr"] - wr1_dedup["true_returned_inr"], 2)
    wr1_inflation_pct = round(100.0 * wr1_inflation / wr1_dedup["true_returned_inr"], 2)

    # ------------------------------------------------------------------
    # War Room 2: VIPs at Risk
    # ------------------------------------------------------------------
    wr2_vips = fetch_dicts(conn, """
        WITH vip_spend AS (
            SELECT c.customer_id, c.full_name, c.city, c.loyalty_tier,
                   COUNT(o.order_id) AS delivered_orders,
                   ROUND(SUM(o.order_amount_inr), 2) AS delivered_spend_inr
            FROM customers c
            INNER JOIN shop_orders o ON c.customer_id = o.customer_id
            WHERE c.loyalty_tier IN ('Platinum', 'Gold')
              AND o.order_status = 'DELIVERED'
            GROUP BY c.customer_id, c.full_name, c.city, c.loyalty_tier
            HAVING SUM(o.order_amount_inr) >= 10000
        ),
        multi_ticket_orders AS (
            SELECT o.customer_id,
                   COUNT(DISTINCT o.order_id) AS multi_ticket_order_cnt,
                   MAX(m.tkt_cnt) AS max_tickets_on_one_order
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
            SELECT customer_id, COUNT(*) AS open_or_escalated_cnt
            FROM helpdesk_tickets
            WHERE ticket_status IN ('OPEN', 'ESCALATED')
            GROUP BY customer_id
        )
        SELECT v.customer_id, v.full_name, v.city, v.loyalty_tier,
               v.delivered_orders, v.delivered_spend_inr,
               m.max_tickets_on_one_order, a.open_or_escalated_cnt
        FROM vip_spend v
        INNER JOIN multi_ticket_orders m ON v.customer_id = m.customer_id
        INNER JOIN active_tickets a ON v.customer_id = a.customer_id
        ORDER BY v.delivered_spend_inr DESC, v.customer_id ASC
    """)

    # ------------------------------------------------------------------
    # War Room 3: Ghost Policy & SLA Breach Audit
    # ------------------------------------------------------------------
    wr3_naive = fetch_dicts(conn, """
        SELECT COUNT(*) AS total_rule_reviews,
               SUM(CASE WHEN t.resolved_at IS NULL THEN 1 ELSE 0 END) AS hidden_unresolved_nulls,
               SUM(CASE WHEN t.resolved_at IS NOT NULL
                         AND (julianday(t.resolved_at) - julianday(t.created_at)) * 24.0 > p.sla_hours
                        THEN 1 ELSE 0 END) AS visible_breaches
        FROM ticket_qa_reviews r
        INNER JOIN policy_rules p ON r.triggered_rule_id = p.rule_id
        INNER JOIN helpdesk_tickets t ON r.ticket_id = t.ticket_id
    """)[0]
    wr3_by_role = fetch_dicts(conn, """
        SELECT r.reviewer_role,
               COUNT(*) AS resolved_rule_reviews,
               SUM(CASE WHEN (julianday(t.resolved_at) - julianday(t.created_at)) * 24.0 > p.sla_hours
                        THEN 1 ELSE 0 END) AS sla_breaches,
               ROUND(100.0 * SUM(CASE WHEN (julianday(t.resolved_at) - julianday(t.created_at)) * 24.0 > p.sla_hours
                                      THEN 1 ELSE 0 END) / COUNT(*), 2) AS breach_rate_pct
        FROM ticket_qa_reviews r
        INNER JOIN policy_rules p ON r.triggered_rule_id = p.rule_id
        INNER JOIN helpdesk_tickets t ON r.ticket_id = t.ticket_id
        WHERE t.resolved_at IS NOT NULL
        GROUP BY r.reviewer_role
        ORDER BY breach_rate_pct DESC, r.reviewer_role ASC
    """)
    wr3_ghost_policy = fetch_dicts(conn, """
        SELECT p.rule_id, p.rule_name, p.active_flag,
               COUNT(r.review_id) AS unexpected_fire_count
        FROM policy_rules p
        INNER JOIN ticket_qa_reviews r ON p.rule_id = r.triggered_rule_id
        WHERE p.active_flag = 0
        GROUP BY p.rule_id, p.rule_name, p.active_flag
    """)
    assert wr3_ghost_policy[0]["rule_id"] == "POL-010"
    assert wr3_ghost_policy[0]["unexpected_fire_count"] == 217

    # ------------------------------------------------------------------
    # War Room 4: First-Ticket Time-to-Complaint
    # ------------------------------------------------------------------
    wr4_by_channel = fetch_dicts(conn, """
        WITH first_ticket AS (
            SELECT t.order_id, t.ticket_id, t.channel, o.delivery_date, t.created_at,
                   (julianday(t.created_at) - julianday(o.delivery_date || ' 00:00:00')) AS days_after_delivery,
                   ROW_NUMBER() OVER (
                       PARTITION BY t.order_id
                       ORDER BY t.created_at ASC, t.ticket_id ASC
                   ) AS rn
            FROM helpdesk_tickets t
            INNER JOIN shop_orders o ON t.order_id = o.order_id
            WHERE o.delivery_date IS NOT NULL
        )
        SELECT channel,
               COUNT(*) AS first_ticket_orders,
               ROUND(AVG(days_after_delivery), 2) AS avg_days_after_delivery,
               ROUND(MIN(days_after_delivery), 2) AS min_days_after_delivery,
               ROUND(MAX(days_after_delivery), 2) AS max_days_after_delivery,
               SUM(CASE WHEN days_after_delivery < 0 THEN 1 ELSE 0 END) AS pre_delivery_tickets
        FROM first_ticket
        WHERE rn = 1
        GROUP BY channel
        ORDER BY avg_days_after_delivery DESC, channel ASC
    """)
    wr4_total_orders = sum(r["first_ticket_orders"] for r in wr4_by_channel)
    wr4_total_pre_delivery = sum(r["pre_delivery_tickets"] for r in wr4_by_channel)

    # ------------------------------------------------------------------
    # War Room 5: City-Wise 80/20 Escalation Pareto
    # ------------------------------------------------------------------
    wr5_pareto = fetch_dicts(conn, """
        WITH city_defect_urgent AS (
            SELECT c.city, d.defect_category, COUNT(DISTINCT t.ticket_id) AS urgent_tickets
            FROM helpdesk_tickets t
            INNER JOIN customers c ON t.customer_id = c.customer_id
            INNER JOIN defect_tags d ON t.ticket_id = d.ticket_id
            WHERE t.priority = 'URGENT'
              AND c.city IN ('Bengaluru', 'Mumbai')
            GROUP BY c.city, d.defect_category
        ),
        pareto AS (
            SELECT city, defect_category, urgent_tickets,
                   SUM(urgent_tickets) OVER (PARTITION BY city) AS city_total_urgent_tags,
                   SUM(urgent_tickets) OVER (
                       PARTITION BY city
                       ORDER BY urgent_tickets DESC, defect_category ASC
                       ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                   ) AS cumulative_urgent_tags
            FROM city_defect_urgent
        )
        SELECT city, defect_category, urgent_tickets, city_total_urgent_tags,
               ROUND(100.0 * urgent_tickets / city_total_urgent_tags, 2) AS share_pct,
               ROUND(100.0 * cumulative_urgent_tags / city_total_urgent_tags, 2) AS cum_share_pct
        FROM pareto
        ORDER BY city ASC, urgent_tickets DESC, defect_category ASC
    """)

    # ------------------------------------------------------------------
    # Senior Stretch Cases W1-W3
    # ------------------------------------------------------------------
    w1_result = fetch_dicts(conn, """
        SELECT COUNT(*) AS order_count,
               COUNT(DISTINCT o.customer_id) AS distinct_customers,
               ROUND(SUM(o.order_amount_inr), 2) AS total_inr
        FROM shop_orders o
        WHERE o.order_status = 'DELIVERED'
          AND EXISTS (
              SELECT 1 FROM helpdesk_tickets t
              INNER JOIN defect_tags d ON t.ticket_id = d.ticket_id
              WHERE t.order_id = o.order_id AND d.defect_category = 'DAMAGED_ITEM'
          )
          AND EXISTS (
              SELECT 1 FROM helpdesk_tickets t
              INNER JOIN ticket_qa_reviews r ON t.ticket_id = r.ticket_id
              WHERE t.order_id = o.order_id AND r.triggered_rule_id = 'POL-007'
          )
    """)[0]

    w2_result = fetch_dicts(conn, """
        WITH lagged_orders AS (
            SELECT c.loyalty_tier, o.customer_id, o.order_date,
                   LAG(o.order_date) OVER (
                       PARTITION BY o.customer_id
                       ORDER BY o.order_date ASC, o.order_id ASC
                   ) AS prev_order_date
            FROM shop_orders o
            INNER JOIN customers c ON o.customer_id = c.customer_id
        )
        SELECT loyalty_tier,
               COUNT(*) AS gap_intervals,
               ROUND(AVG(julianday(order_date) - julianday(prev_order_date)), 2) AS avg_days_between_orders,
               CAST(MIN(julianday(order_date) - julianday(prev_order_date)) AS INTEGER) AS min_days,
               CAST(MAX(julianday(order_date) - julianday(prev_order_date)) AS INTEGER) AS max_days
        FROM lagged_orders
        WHERE prev_order_date IS NOT NULL
        GROUP BY loyalty_tier
        ORDER BY avg_days_between_orders ASC, loyalty_tier ASC
    """)

    w3_result = fetch_dicts(conn, """
        WITH order_categories AS (
            SELECT DISTINCT order_id, category FROM order_items
        ),
        ticketed_orders AS (
            SELECT DISTINCT order_id FROM helpdesk_tickets
        )
        SELECT oc.category,
               COUNT(*) AS category_orders,
               SUM(CASE WHEN t.order_id IS NOT NULL THEN 1 ELSE 0 END) AS ticketed_category_orders,
               ROUND(100.0 * SUM(CASE WHEN t.order_id IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS ticket_rate_pct
        FROM order_categories oc
        LEFT JOIN ticketed_orders t ON oc.order_id = t.order_id
        GROUP BY oc.category
        ORDER BY ticket_rate_pct DESC, oc.category ASC
    """)

    payload = {
        "dataset_name": "BazaarPulse Support Lab — Phase 2",
        "repo_url": "https://github.com/AzDevops143/-bazaarpulse-sql-lab",
        "seed": 20261227,
        "table_row_counts": counts,
        "ch1_joins_and_fanout": {
            "shop_orders_inner_join_customers_rows": inner_join_rows,
            "zero_order_customers_count": zero_order_customers_count,
            "zero_order_customers_sample": zero_order_customers_sample,
            "pol_007_fanout_summary": pol007_fanout,
            "pol_007_fanout_by_defect": pol007_by_defect,
        },
        "ch2_ctes_and_case_when": {
            "city_refund_and_cancel_rates": city_rates,
        },
        "ch3_window_functions": {
            "top2_orders_per_loyalty_tier": top2_per_tier,
            "rank_vs_dense_rank_tie_example": rank_tie_example,
            "mom_revenue_lag_2026_06_to_11": mom_lag_2026,
        },
        "war_room_1_phantom_revenue": {
            "all_returned_orders": wr1_all_returned,
            "naive_buggy_join": wr1_naive,
            "deduplicated_truth": wr1_dedup,
            "inflation_inr": wr1_inflation,
            "inflation_pct": wr1_inflation_pct,
            "dedup_by_defect_category": wr1_by_category,
        },
        "war_room_2_vips_at_risk": {
            "qualifying_vip_count": len(wr2_vips),
            "vips": wr2_vips,
        },
        "war_room_3_ghost_policy_and_sla": {
            "naive_audit": wr3_naive,
            "resolved_rule_reviews_total": sum(r["resolved_rule_reviews"] for r in wr3_by_role),
            "resolved_sla_breaches_total": sum(r["sla_breaches"] for r in wr3_by_role),
            "by_reviewer_role": wr3_by_role,
            "ghost_inactive_policies": wr3_ghost_policy,
        },
        "war_room_4_first_ticket_time": {
            "delivered_orders_with_tickets": wr4_total_orders,
            "total_pre_delivery_first_tickets": wr4_total_pre_delivery,
            "by_channel": wr4_by_channel,
        },
        "war_room_5_city_pareto": {
            "rows": wr5_pareto,
        },
        "stretch_cases": {
            "W1_damaged_and_pol007_delivered": w1_result,
            "W2_inter_order_gap_by_tier": w2_result,
            "W3_category_ticket_rate": w3_result,
        },
    }

    out_path = DOCS_DIR / "phase2_verified_results.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"All Phase 2 checks passed! Wrote {out_path} ({out_path.stat().st_size:,} bytes)")
    print(f"Ch 1: INNER={inner_join_rows}, zero-order={zero_order_customers_count}, POL-007 raw={pol007_fanout['raw_join_rows']} vs tickets={pol007_fanout['distinct_tickets']}")
    print(f"WR1: naive={wr1_naive['naive_joined_rows']} rows / Rs {wr1_naive['naive_inflated_inr']:,.2f} vs dedup={wr1_dedup['unique_returned_ticketed_orders']} orders / Rs {wr1_dedup['true_returned_inr']:,.2f} (+Rs {wr1_inflation:,.2f} / +{wr1_inflation_pct}%)")
    print(f"WR2: {len(wr2_vips)} VIPs at risk")
    print(f"WR3: resolved={sum(r['resolved_rule_reviews'] for r in wr3_by_role)}, breaches={sum(r['sla_breaches'] for r in wr3_by_role)}, hidden_null={wr3_naive['hidden_unresolved_nulls']}, POL-010={wr3_ghost_policy[0]['unexpected_fire_count']}")
    print(f"WR4: {wr4_total_orders} delivered orders w/ first ticket, {wr4_total_pre_delivery} pre-delivery (<0d)")
    print(f"WR5: {len(wr5_pareto)} Pareto rows (Bengaluru + Mumbai)")
    print(f"W1: {w1_result}")
    print(f"W2: {[(r['loyalty_tier'], r['gap_intervals'], r['avg_days_between_orders']) for r in w2_result]}")
    print(f"W3: {[(r['category'], r['ticket_rate_pct']) for r in w3_result]}")


if __name__ == "__main__":
    main()
