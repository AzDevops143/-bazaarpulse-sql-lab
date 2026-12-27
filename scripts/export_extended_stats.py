#!/usr/bin/env python3
"""Export extended verified statistics from BazaarPulse Support Lab CSVs.

Reads data/*.csv into an in-memory SQLite database (no data or SQL files are
modified) and writes docs/extended_verified_stats.json with exact numbers
for the deep-dive learner handbook.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"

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


def load_csv(conn: sqlite3.Connection, table: str, numeric_cols: dict[str, type]) -> list[str]:
    csv_path = DATA_DIR / f"{table}.csv"
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames
        assert cols is not None
        placeholders = ", ".join("?" for _ in cols)
        sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})"
        batch = []
        for row in reader:
            vals = [
                None if row[c] == "" else (numeric_cols[c](row[c]) if c in numeric_cols else row[c])
                for c in cols
            ]
            batch.append(tuple(vals))
    conn.executemany(sql, batch)
    return cols


def fetch_dicts(conn: sqlite3.Connection, query: str) -> list[dict]:
    cur = conn.execute(query)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def main() -> None:
    conn = sqlite3.connect(":memory:")
    conn.executescript(SQLITE_SCHEMA)
    conn.execute("PRAGMA foreign_keys = ON;")

    table_cols = {
        "customers": load_csv(conn, "customers", {}),
        "shop_orders": load_csv(conn, "shop_orders", {"order_amount_inr": float}),
        "order_items": load_csv(conn, "order_items", {"quantity": int, "unit_price_inr": float}),
        "policy_rules": load_csv(conn, "policy_rules", {"sla_hours": int, "active_flag": int}),
        "helpdesk_tickets": load_csv(conn, "helpdesk_tickets", {}),
        "defect_tags": load_csv(conn, "defect_tags", {}),
        "ticket_qa_reviews": load_csv(conn, "ticket_qa_reviews", {"handling_minutes": float}),
    }

    # 1. Full end-to-end trace of ORD-003254
    ord_row = fetch_dicts(conn, "SELECT * FROM shop_orders WHERE order_id = 'ORD-003254'")[0]
    cust_row = fetch_dicts(
        conn,
        f"SELECT * FROM customers WHERE customer_id = '{ord_row['customer_id']}'",
    )[0]
    cust_row_masked = dict(cust_row)
    cust_row_masked["pwd_hash_prefix12"] = cust_row_masked["pwd_hash"][:12]
    cust_row_masked["pwd_hash_length"] = len(cust_row_masked["pwd_hash"])
    cust_row_masked["pwd_hash"] = f"{cust_row['pwd_hash'][:12]}..."

    ord_items = fetch_dicts(
        conn,
        "SELECT * FROM order_items WHERE order_id = 'ORD-003254' ORDER BY order_item_id",
    )
    ord_tickets = fetch_dicts(
        conn,
        "SELECT * FROM helpdesk_tickets WHERE order_id = 'ORD-003254' ORDER BY created_at, ticket_id",
    )
    ticket_ids = [t["ticket_id"] for t in ord_tickets]
    in_clause = ", ".join(f"'{tid}'" for tid in ticket_ids)

    ord_defects = fetch_dicts(
        conn,
        f"SELECT * FROM defect_tags WHERE ticket_id IN ({in_clause}) ORDER BY ticket_id, logged_at, tag_id",
    )
    ord_reviews = fetch_dicts(
        conn,
        f"SELECT * FROM ticket_qa_reviews WHERE ticket_id IN ({in_clause}) ORDER BY reviewed_at, review_id",
    )
    rule_ids = sorted({r["triggered_rule_id"] for r in ord_reviews if r["triggered_rule_id"]})
    if rule_ids:
        r_clause = ", ".join(f"'{rid}'" for rid in rule_ids)
        ord_policy_rules = fetch_dicts(
            conn,
            f"SELECT * FROM policy_rules WHERE rule_id IN ({r_clause}) ORDER BY rule_id",
        )
    else:
        ord_policy_rules = []

    trace_ord_003254 = {
        "customer": cust_row_masked,
        "shop_order": ord_row,
        "order_items": ord_items,
        "helpdesk_tickets": ord_tickets,
        "defect_tags": ord_defects,
        "ticket_qa_reviews": ord_reviews,
        "matching_policy_rules": ord_policy_rules,
    }

    # 2. City-wise customers + loyalty, single-table orders & order_items breakdowns
    customers_by_city = fetch_dicts(conn, """
        SELECT city, COUNT(*) AS customer_count
        FROM customers
        GROUP BY city
        ORDER BY customer_count DESC, city ASC
    """)
    customers_by_tier = fetch_dicts(conn, """
        SELECT loyalty_tier, COUNT(*) AS customer_count
        FROM customers
        GROUP BY loyalty_tier
        ORDER BY customer_count DESC
    """)
    city_orders_revenue_ref = fetch_dicts(conn, """
        SELECT c.city,
               COUNT(DISTINCT c.customer_id) AS customers_with_orders,
               COUNT(o.order_id) AS order_count,
               ROUND(SUM(o.order_amount_inr), 2) AS total_revenue_inr
        FROM customers c
        JOIN shop_orders o ON c.customer_id = o.customer_id
        GROUP BY c.city
        ORDER BY total_revenue_inr DESC, c.city ASC
    """)
    orders_by_payment = fetch_dicts(conn, """
        SELECT payment_method,
               COUNT(*) AS order_count,
               ROUND(SUM(order_amount_inr), 2) AS total_inr,
               ROUND(AVG(order_amount_inr), 2) AS avg_inr
        FROM shop_orders
        GROUP BY payment_method
        ORDER BY order_count DESC
    """)
    orders_by_status = fetch_dicts(conn, """
        SELECT order_status,
               COUNT(*) AS order_count,
               ROUND(SUM(order_amount_inr), 2) AS total_inr
        FROM shop_orders
        GROUP BY order_status
        ORDER BY order_count DESC
    """)
    orders_by_payment_status = fetch_dicts(conn, """
        SELECT payment_status,
               COUNT(*) AS order_count,
               ROUND(SUM(order_amount_inr), 2) AS total_inr
        FROM shop_orders
        GROUP BY payment_status
        ORDER BY order_count DESC
    """)
    items_by_category = fetch_dicts(conn, """
        SELECT category,
               COUNT(*) AS item_rows,
               SUM(quantity) AS total_units,
               ROUND(SUM(quantity * unit_price_inr), 2) AS gross_revenue_inr
        FROM order_items
        GROUP BY category
        ORDER BY item_rows DESC
    """)

    # 3. Channel & priority backlog (single-table: helpdesk_tickets)
    tickets_by_channel = fetch_dicts(conn, """
        SELECT channel, COUNT(*) AS total_tickets
        FROM helpdesk_tickets
        GROUP BY channel
        ORDER BY total_tickets DESC
    """)
    open_by_channel = fetch_dicts(conn, """
        SELECT channel, COUNT(*) AS open_tickets
        FROM helpdesk_tickets
        WHERE ticket_status = 'OPEN'
        GROUP BY channel
        ORDER BY open_tickets DESC, channel ASC
    """)
    urgent_open_by_channel = fetch_dicts(conn, """
        SELECT channel, COUNT(*) AS urgent_open_tickets
        FROM helpdesk_tickets
        WHERE ticket_status = 'OPEN' AND priority = 'URGENT'
        GROUP BY channel
        ORDER BY urgent_open_tickets DESC, channel ASC
    """)
    open_by_priority = fetch_dicts(conn, """
        SELECT priority, COUNT(*) AS open_tickets
        FROM helpdesk_tickets
        WHERE ticket_status = 'OPEN'
        GROUP BY priority
        ORDER BY open_tickets DESC, priority ASC
    """)

    # 4. BETWEEN timestamp trap proof on helpdesk_tickets (2026-12-20)
    between_midnight = conn.execute("""
        SELECT COUNT(*) FROM helpdesk_tickets
        WHERE created_at BETWEEN '2026-12-20 00:00:00' AND '2026-12-20 00:00:00'
    """).fetchone()[0]
    between_date_only_sqlite = conn.execute("""
        SELECT COUNT(*) FROM helpdesk_tickets
        WHERE created_at BETWEEN '2026-12-20' AND '2026-12-20'
    """).fetchone()[0]
    between_full_day = conn.execute("""
        SELECT COUNT(*) FROM helpdesk_tickets
        WHERE created_at BETWEEN '2026-12-20 00:00:00' AND '2026-12-20 23:59:59'
    """).fetchone()[0]
    half_open_full_day = conn.execute("""
        SELECT COUNT(*) FROM helpdesk_tickets
        WHERE created_at >= '2026-12-20 00:00:00' AND created_at < '2026-12-21 00:00:00'
    """).fetchone()[0]
    dec20_min_max = fetch_dicts(conn, """
        SELECT MIN(created_at) AS min_created_at, MAX(created_at) AS max_created_at
        FROM helpdesk_tickets
        WHERE created_at >= '2026-12-20 00:00:00' AND created_at < '2026-12-21 00:00:00'
    """)[0]
    between_trap_proof = {
        "target_date": "2026-12-20",
        "between_midnight_equiv_mysql_date_literal": between_midnight,
        "between_date_only_sqlite_text": between_date_only_sqlite,
        "between_00_00_00_to_23_59_59": between_full_day,
        "half_open_ge_dec20_lt_dec21": half_open_full_day,
        "dec20_min_max_created_at": dec20_min_max,
        "explanation": (
            "In MySQL 8, BETWEEN '2026-12-20' AND '2026-12-20' widens to "
            "'2026-12-20 00:00:00' AND '2026-12-20 00:00:00', silently missing "
            f"all {half_open_full_day} tickets created later that day."
        ),
    }

    # 5. NOT IN (NULL) trap proof on ticket_qa_reviews
    not_in_with_null = conn.execute("""
        SELECT COUNT(*) FROM ticket_qa_reviews
        WHERE triggered_rule_id NOT IN ('POL-001', NULL)
    """).fetchone()[0]
    not_in_clean_non_null = conn.execute("""
        SELECT COUNT(*) FROM ticket_qa_reviews
        WHERE triggered_rule_id IS NOT NULL AND triggered_rule_id <> 'POL-001'
    """).fetchone()[0]
    pol_001_count = conn.execute("""
        SELECT COUNT(*) FROM ticket_qa_reviews
        WHERE triggered_rule_id = 'POL-001'
    """).fetchone()[0]
    null_rule_count = conn.execute("""
        SELECT COUNT(*) FROM ticket_qa_reviews
        WHERE triggered_rule_id IS NULL
    """).fetchone()[0]
    not_in_trap_proof = {
        "total_review_rows": 3500,
        "pol_001_count": pol_001_count,
        "null_triggered_rule_count": null_rule_count,
        "not_in_pol001_and_null_count": not_in_with_null,
        "is_not_null_and_neq_pol001_count": not_in_clean_non_null,
        "check_sum_equals_total": (pol_001_count + null_rule_count + not_in_clean_non_null) == 3500,
    }

    # 6. Full policy_rules + table grain catalog + sample rows
    all_policy_rules = fetch_dicts(conn, "SELECT * FROM policy_rules ORDER BY rule_id")
    policy_rule_fire_counts = fetch_dicts(conn, """
        SELECT p.rule_id, p.rule_name, p.severity, p.sla_hours, p.active_flag,
               COUNT(r.review_id) AS review_fire_count
        FROM policy_rules p
        LEFT JOIN ticket_qa_reviews r ON p.rule_id = r.triggered_rule_id
        GROUP BY p.rule_id
        ORDER BY p.rule_id
    """)
    table_grain_catalog = [
        {
            "table": "customers",
            "rows": 2000,
            "column_count": len(table_cols["customers"]),
            "columns": table_cols["customers"],
            "pk": "customer_id",
            "grain": "One registered shopper account on BazaarPulse",
        },
        {
            "table": "shop_orders",
            "rows": 6000,
            "column_count": len(table_cols["shop_orders"]),
            "columns": table_cols["shop_orders"],
            "pk": "order_id",
            "grain": "One checkout order placed by a customer",
        },
        {
            "table": "order_items",
            "rows": 9000,
            "column_count": len(table_cols["order_items"]),
            "columns": table_cols["order_items"],
            "pk": "order_item_id",
            "grain": "One product SKU line item inside an order",
        },
        {
            "table": "policy_rules",
            "rows": 12,
            "column_count": len(table_cols["policy_rules"]),
            "columns": table_cols["policy_rules"],
            "pk": "rule_id",
            "grain": "One automated QA/escalation policy rule definition",
        },
        {
            "table": "helpdesk_tickets",
            "rows": 4500,
            "column_count": len(table_cols["helpdesk_tickets"]),
            "columns": table_cols["helpdesk_tickets"],
            "pk": "ticket_id",
            "grain": "One customer support ticket raised against an order",
        },
        {
            "table": "defect_tags",
            "rows": 6000,
            "column_count": len(table_cols["defect_tags"]),
            "columns": table_cols["defect_tags"],
            "pk": "tag_id",
            "grain": "One defect label attached to a helpdesk ticket",
        },
        {
            "table": "ticket_qa_reviews",
            "rows": 3500,
            "column_count": len(table_cols["ticket_qa_reviews"]),
            "columns": table_cols["ticket_qa_reviews"],
            "pk": "review_id",
            "grain": "One QA or specialist review event logged on a ticket",
        },
    ]
    sample_extra_tables = {
        "order_items": fetch_dicts(conn, "SELECT * FROM order_items ORDER BY order_item_id LIMIT 3"),
        "defect_tags": fetch_dicts(conn, "SELECT * FROM defect_tags ORDER BY tag_id LIMIT 3"),
        "ticket_qa_reviews": fetch_dicts(conn, "SELECT * FROM ticket_qa_reviews ORDER BY review_id LIMIT 3"),
    }

    # 7. Indian phone number INT overflow proof
    INT_MAX = 2_147_483_647
    phone_samples = fetch_dicts(conn, """
        SELECT customer_id, full_name, phone_number
        FROM customers
        WHERE phone_number IS NOT NULL
        ORDER BY customer_id
        LIMIT 5
    """)
    phone_digits = [int(r["phone_number"].split("-")[1]) for r in phone_samples]
    all_non_null_phones = conn.execute(
        "SELECT phone_number FROM customers WHERE phone_number IS NOT NULL"
    ).fetchall()
    all_digits = [int(p[0].split("-")[1]) for p in all_non_null_phones]
    phone_int_overflow_check = {
        "mysql_signed_int_max": INT_MAX,
        "non_null_phone_count": len(all_digits),
        "min_10digit_phone": min(all_digits),
        "max_10digit_phone": max(all_digits),
        "count_exceeding_int_max": sum(1 for d in all_digits if d > INT_MAX),
        "sample_rows": [
            {
                "customer_id": r["customer_id"],
                "full_name": r["full_name"],
                "phone_number": r["phone_number"],
                "as_10digit_int": d,
                "exceeds_signed_int_max": d > INT_MAX,
            }
            for r, d in zip(phone_samples, phone_digits)
        ],
    }

    # 8. Stretch queries S1-S5 verification
    s1_cancelled_or_failed = fetch_dicts(conn, """
        SELECT payment_method, COUNT(*) AS order_count
        FROM shop_orders
        WHERE order_status = 'CANCELLED' OR payment_status = 'FAILED'
        GROUP BY payment_method
        ORDER BY order_count DESC, payment_method ASC
    """)
    s1_cancelled_only = fetch_dicts(conn, """
        SELECT payment_method, COUNT(*) AS cancelled_count
        FROM shop_orders
        WHERE order_status = 'CANCELLED'
        GROUP BY payment_method
        ORDER BY cancelled_count DESC, payment_method ASC
    """)
    s1_failed_only = fetch_dicts(conn, """
        SELECT payment_method, COUNT(*) AS failed_payment_count
        FROM shop_orders
        WHERE payment_status = 'FAILED'
        GROUP BY payment_method
        ORDER BY failed_payment_count DESC, payment_method ASC
    """)
    s1_cancelled_and_failed = fetch_dicts(conn, """
        SELECT payment_method, COUNT(*) AS both_count
        FROM shop_orders
        WHERE order_status = 'CANCELLED' AND payment_status = 'FAILED'
        GROUP BY payment_method
        ORDER BY both_count DESC, payment_method ASC
    """)
    s2_l2_stats = fetch_dicts(conn, """
        SELECT
            COUNT(*) AS total_l2_reviews,
            ROUND(AVG(handling_minutes), 2) AS avg_min_all_l2,
            SUM(CASE WHEN triggered_rule_id IS NOT NULL THEN 1 ELSE 0 END) AS l2_with_rule,
            ROUND(AVG(CASE WHEN triggered_rule_id IS NOT NULL THEN handling_minutes END), 2) AS avg_min_excl_null_rule,
            SUM(CASE WHEN triggered_rule_id IS NULL THEN 1 ELSE 0 END) AS l2_with_null_rule,
            ROUND(AVG(CASE WHEN triggered_rule_id IS NULL THEN handling_minutes END), 2) AS avg_min_only_null_rule
        FROM ticket_qa_reviews
        WHERE reviewer_role = 'L2_SPECIALIST'
    """)[0]
    s3_refund_and_upi_count = conn.execute("""
        SELECT COUNT(*) FROM helpdesk_tickets
        WHERE LOWER(customer_message) LIKE '%refund%'
          AND LOWER(customer_message) LIKE '%upi%'
    """).fetchone()[0]
    s3_sample = fetch_dicts(conn, """
        SELECT ticket_id, order_id, channel, ticket_status, customer_message
        FROM helpdesk_tickets
        WHERE LOWER(customer_message) LIKE '%refund%'
          AND LOWER(customer_message) LIKE '%upi%'
        ORDER BY created_at DESC, ticket_id DESC
        LIMIT 5
    """)
    s4_top4_cities = customers_by_city[:4]
    s5_multi_ticket_dist = fetch_dicts(conn, """
        SELECT ticket_cnt, COUNT(*) AS order_count
        FROM (
            SELECT order_id, COUNT(*) AS ticket_cnt
            FROM helpdesk_tickets
            GROUP BY order_id
        )
        GROUP BY ticket_cnt
        ORDER BY ticket_cnt DESC
    """)
    s5_multi_ticket_count = conn.execute("""
        SELECT COUNT(*) FROM (
            SELECT order_id FROM helpdesk_tickets GROUP BY order_id HAVING COUNT(*) > 1
        )
    """).fetchone()[0]
    s5_top_order = fetch_dicts(conn, """
        SELECT order_id, COUNT(*) AS ticket_count
        FROM helpdesk_tickets
        GROUP BY order_id
        ORDER BY ticket_count DESC, order_id ASC
        LIMIT 5
    """)

    # 9. Extra shop_orders stats
    shop_orders_summary = fetch_dicts(conn, """
        SELECT
            COUNT(*) AS total_orders,
            COUNT(DISTINCT customer_id) AS distinct_ordering_customers,
            MIN(order_date) AS min_order_date,
            MAX(order_date) AS max_order_date,
            ROUND(MIN(order_amount_inr), 2) AS min_order_amount_inr,
            ROUND(MAX(order_amount_inr), 2) AS max_order_amount_inr,
            ROUND(AVG(order_amount_inr), 2) AS avg_order_amount_inr,
            ROUND(SUM(order_amount_inr), 2) AS total_order_amount_inr,
            SUM(CASE WHEN delivery_date IS NULL THEN 1 ELSE 0 END) AS null_delivery_date_count,
            SUM(CASE WHEN order_status = 'DELIVERED' THEN 1 ELSE 0 END) AS delivered_count,
            SUM(CASE WHEN order_status = 'RETURNED' THEN 1 ELSE 0 END) AS returned_count,
            SUM(CASE WHEN order_status = 'CANCELLED' THEN 1 ELSE 0 END) AS cancelled_count,
            SUM(CASE WHEN order_status = 'SHIPPED' THEN 1 ELSE 0 END) AS shipped_count,
            SUM(CASE WHEN order_status = 'PROCESSING' THEN 1 ELSE 0 END) AS processing_count
        FROM shop_orders
    """)[0]

    payload = {
        "dataset_name": "BazaarPulse Support Lab",
        "generated_from_csv_seed": 20261227,
        "ord_003254_full_trace": trace_ord_003254,
        "breakdowns": {
            "customers_by_city": customers_by_city,
            "customers_by_tier": customers_by_tier,
            "city_orders_revenue_join_ref": city_orders_revenue_ref,
            "orders_by_payment_method": orders_by_payment,
            "orders_by_status": orders_by_status,
            "orders_by_payment_status": orders_by_payment_status,
            "order_items_by_category": items_by_category,
        },
        "helpdesk_backlog": {
            "tickets_by_channel": tickets_by_channel,
            "open_by_channel": open_by_channel,
            "urgent_open_by_channel": urgent_open_by_channel,
            "open_by_priority": open_by_priority,
        },
        "trap_proofs": {
            "between_datetime_trap": between_trap_proof,
            "not_in_null_trap": not_in_trap_proof,
            "indian_phone_int_overflow": phone_int_overflow_check,
        },
        "policy_rules_all_12": all_policy_rules,
        "policy_rule_fire_counts": policy_rule_fire_counts,
        "table_grain_catalog": table_grain_catalog,
        "sample_extra_tables": sample_extra_tables,
        "stretch_queries": {
            "S1_cancelled_or_failed_by_payment": s1_cancelled_or_failed,
            "S1_cancelled_only_by_payment": s1_cancelled_only,
            "S1_failed_payment_only_by_payment": s1_failed_only,
            "S1_cancelled_and_failed_by_payment": s1_cancelled_and_failed,
            "S2_l2_specialist_stats": s2_l2_stats,
            "S3_refund_and_upi_count": s3_refund_and_upi_count,
            "S3_refund_and_upi_sample": s3_sample,
            "S4_top4_cities_by_customers": s4_top4_cities,
            "S5_multi_ticket_order_count": s5_multi_ticket_count,
            "S5_ticket_count_distribution": s5_multi_ticket_dist,
            "S5_top5_orders_by_tickets": s5_top_order,
        },
        "shop_orders_summary": shop_orders_summary,
    }

    out_path = DOCS_DIR / "extended_verified_stats.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} ({out_path.stat().st_size:,} bytes)")
    print(
        f"ORD-003254 trace: {len(ord_items)} items, {len(ord_tickets)} tickets, "
        f"{len(ord_defects)} defects, {len(ord_reviews)} QA reviews, "
        f"{len(ord_policy_rules)} matching rules"
    )
    print(
        f"BETWEEN trap (2026-12-20): midnight={between_midnight}, "
        f"23:59:59={between_full_day}, half_open={half_open_full_day}"
    )
    print(
        f"NOT IN (NULL) trap: with_null={not_in_with_null}, "
        f"clean_non_null={not_in_clean_non_null}, pol001={pol_001_count}, null={null_rule_count}"
    )
    print(
        f"Phone INT overflow: {phone_int_overflow_check['count_exceeding_int_max']}/"
        f"{phone_int_overflow_check['non_null_phone_count']} exceed {INT_MAX:,}"
    )
    print(
        f"S2 L2_SPECIALIST avg_min excl NULL={s2_l2_stats['avg_min_excl_null_rule']} "
        f"(n={s2_l2_stats['l2_with_rule']}), all={s2_l2_stats['avg_min_all_l2']}"
    )
    print(f"S3 refund+UPI tickets: {s3_refund_and_upi_count}")
    print(f"S4 top 4 cities: {[(r['city'], r['customer_count']) for r in s4_top4_cities]}")
    print(f"S5 multi-ticket orders: {s5_multi_ticket_count}, top: {s5_top_order[0]}")


if __name__ == "__main__":
    main()
