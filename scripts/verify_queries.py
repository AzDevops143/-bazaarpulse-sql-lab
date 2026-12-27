#!/usr/bin/env python3
"""Verify BazaarPulse Support Lab data integrity and execute all SQL labs.

Loads data/*.csv into an in-memory SQLite database (foreign_keys = ON),
enforces PK/FK/UNIQUE/NOT NULL/CHECK rules, runs all Chapter 3 practice
queries plus Labs 1-5, checks originality, and writes docs/verified_results.json.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
SQL_DIR = ROOT / "sql"

# Optional local-only forbidden-term list (kept empty in public repo)
FORBIDDEN_TERMS: tuple[str, ...] = ()

SQLITE_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE customers (
    customer_id  TEXT PRIMARY KEY,
    full_name    TEXT NOT NULL,
    email_id     TEXT NOT NULL UNIQUE,
    phone_number TEXT UNIQUE,
    city         TEXT NOT NULL,
    signup_date  TEXT NOT NULL,
    loyalty_tier TEXT NOT NULL CHECK (loyalty_tier IN ('Standard', 'Silver', 'Gold', 'Platinum')),
    pwd_hash     TEXT NOT NULL CHECK (length(pwd_hash) = 64)
);

CREATE TABLE shop_orders (
    order_id         TEXT PRIMARY KEY,
    customer_id      TEXT NOT NULL REFERENCES customers(customer_id),
    order_date       TEXT NOT NULL,
    delivery_date    TEXT,
    order_status     TEXT NOT NULL CHECK (order_status IN ('DELIVERED', 'SHIPPED', 'PROCESSING', 'CANCELLED', 'RETURNED')),
    payment_method   TEXT NOT NULL CHECK (payment_method IN ('UPI', 'COD', 'CREDIT_CARD', 'DEBIT_CARD', 'NETBANKING', 'WALLET')),
    payment_status   TEXT NOT NULL CHECK (payment_status IN ('PAID', 'PENDING', 'FAILED', 'REFUNDED')),
    order_amount_inr REAL NOT NULL CHECK (order_amount_inr >= 0)
);

CREATE TABLE order_items (
    order_item_id  TEXT PRIMARY KEY,
    order_id       TEXT NOT NULL REFERENCES shop_orders(order_id),
    product_name   TEXT NOT NULL,
    category       TEXT NOT NULL CHECK (category IN ('Electronics', 'Apparel', 'Home & Kitchen', 'Beauty', 'Books', 'Fitness')),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_inr REAL NOT NULL CHECK (unit_price_inr > 0)
);

CREATE TABLE policy_rules (
    rule_id     TEXT PRIMARY KEY,
    rule_name   TEXT NOT NULL,
    severity    TEXT NOT NULL CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    sla_hours   INTEGER NOT NULL CHECK (sla_hours > 0),
    active_flag INTEGER NOT NULL CHECK (active_flag IN (0, 1))
);

CREATE TABLE helpdesk_tickets (
    ticket_id        TEXT PRIMARY KEY,
    order_id         TEXT NOT NULL REFERENCES shop_orders(order_id),
    customer_id      TEXT NOT NULL REFERENCES customers(customer_id),
    channel          TEXT NOT NULL CHECK (channel IN ('APP_CHAT', 'EMAIL', 'PHONE', 'WHATSAPP')),
    ticket_status    TEXT NOT NULL CHECK (ticket_status IN ('OPEN', 'IN_PROGRESS', 'ESCALATED', 'RESOLVED', 'CLOSED')),
    priority         TEXT NOT NULL CHECK (priority IN ('LOW', 'MEDIUM', 'HIGH', 'URGENT')),
    customer_message TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    resolved_at      TEXT
);

CREATE TABLE defect_tags (
    tag_id          TEXT PRIMARY KEY,
    ticket_id       TEXT NOT NULL REFERENCES helpdesk_tickets(ticket_id),
    defect_category TEXT NOT NULL CHECK (defect_category IN (
        'LATE_DELIVERY', 'DAMAGED_ITEM', 'MISSING_PART', 'WRONG_SIZE',
        'REFUND_DELAY', 'BILLING_ERROR', 'PACKAGING_ISSUE', 'QUALITY_MISMATCH'
    )),
    detected_by     TEXT NOT NULL CHECK (detected_by IN ('CUSTOMER', 'QA_BOT', 'WAREHOUSE_SCAN')),
    logged_at       TEXT NOT NULL
);

CREATE TABLE ticket_qa_reviews (
    review_id         TEXT PRIMARY KEY,
    ticket_id         TEXT NOT NULL REFERENCES helpdesk_tickets(ticket_id),
    reviewer_role     TEXT NOT NULL CHECK (reviewer_role IN ('L1_AGENT', 'L2_SPECIALIST', 'TEAM_LEAD', 'QA_AUDITOR')),
    triggered_rule_id TEXT REFERENCES policy_rules(rule_id),
    decision          TEXT NOT NULL CHECK (decision IN ('APPROVED', 'ESCALATED', 'NEEDS_INFO', 'REJECTED')),
    handling_minutes  REAL NOT NULL CHECK (handling_minutes >= 0),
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
        batch = []
        for row in reader:
            vals = []
            for c in cols:
                v = row[c]
                if v == "":
                    vals.append(None)
                elif c in numeric_cols:
                    vals.append(numeric_cols[c](v))
                else:
                    vals.append(v)
            batch.append(tuple(vals))
    conn.executemany(sql, batch)
    return len(batch)


def fetch_dicts(conn: sqlite3.Connection, query: str) -> list[dict]:
    cur = conn.execute(query)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def verify_data_hygiene() -> dict:
    hits = []
    scan_paths = list(DATA_DIR.glob("*.csv")) + list(SQL_DIR.glob("*.sql"))
    if FORBIDDEN_TERMS:
        for p in scan_paths:
            text = p.read_text(encoding="utf-8").lower()
            for term in FORBIDDEN_TERMS:
                if term in text:
                    hits.append({"file": str(p.relative_to(ROOT)), "term": term})
    return {"checked_files": len(scan_paths), "forbidden_term_hits": hits}


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(":memory:")
    conn.executescript(SQLITE_SCHEMA)
    conn.execute("PRAGMA foreign_keys = ON;")

    row_counts = {}
    row_counts["customers"] = load_csv(conn, "customers", {})
    row_counts["shop_orders"] = load_csv(conn, "shop_orders", {"order_amount_inr": float})
    row_counts["order_items"] = load_csv(conn, "order_items", {"quantity": int, "unit_price_inr": float})
    row_counts["policy_rules"] = load_csv(conn, "policy_rules", {"sla_hours": int, "active_flag": int})
    row_counts["helpdesk_tickets"] = load_csv(conn, "helpdesk_tickets", {})
    row_counts["defect_tags"] = load_csv(conn, "defect_tags", {})
    row_counts["ticket_qa_reviews"] = load_csv(conn, "ticket_qa_reviews", {"handling_minutes": float})

    # Foreign key check & logical consistency assertions
    fk_errors = conn.execute("PRAGMA foreign_key_check;").fetchall()
    assert not fk_errors, f"FK errors detected: {fk_errors}"

    # Verify every order's order_amount_inr matches SUM(quantity * unit_price_inr)
    amt_mismatch = conn.execute("""
        SELECT COUNT(*)
        FROM shop_orders o
        JOIN (
            SELECT order_id, ROUND(SUM(quantity * unit_price_inr), 2) AS calc_total
            FROM order_items
            GROUP BY order_id
        ) i ON o.order_id = i.order_id
        WHERE ABS(o.order_amount_inr - i.calc_total) > 0.01
    """).fetchone()[0]
    assert amt_mismatch == 0, f"Order amount mismatch on {amt_mismatch} orders!"

    # Verify ticket customer_id always matches parent order's customer_id
    cust_mismatch = conn.execute("""
        SELECT COUNT(*)
        FROM helpdesk_tickets t
        JOIN shop_orders o ON t.order_id = o.order_id
        WHERE t.customer_id != o.customer_id
    """).fetchone()[0]
    assert cust_mismatch == 0, f"Ticket customer mismatch on {cust_mismatch} rows!"

    # Verify 02_seed_data.sql batch insert count matches CSV row count
    seed_text = (SQL_DIR / "02_seed_data.sql").read_text(encoding="utf-8")
    seed_row_lines = sum(1 for line in seed_text.splitlines() if line.startswith("  ('"))
    total_rows = sum(row_counts.values())
    assert seed_row_lines == total_rows, f"Seed INSERT rows ({seed_row_lines}) != CSV total ({total_rows})"

    # Multi-ticket order showcase (for Chapter 2 ER diagram & quiz)
    multi_ticket_summary = fetch_dicts(conn, """
        SELECT o.order_id, o.customer_id, c.full_name, c.city,
               o.order_status, o.payment_method, o.order_amount_inr,
               COUNT(t.ticket_id) AS ticket_count
        FROM shop_orders o
        JOIN customers c ON o.customer_id = c.customer_id
        JOIN helpdesk_tickets t ON o.order_id = t.order_id
        GROUP BY o.order_id
        HAVING COUNT(t.ticket_id) >= 3
        ORDER BY ticket_count DESC, o.order_amount_inr DESC
        LIMIT 5
    """)
    showcase_oid = multi_ticket_summary[0]["order_id"]
    showcase_tickets = fetch_dicts(conn, f"""
        SELECT t.ticket_id, t.channel, t.ticket_status, t.priority,
               t.created_at, t.customer_message,
               GROUP_CONCAT(d.defect_category, ', ') AS defect_categories
        FROM helpdesk_tickets t
        LEFT JOIN defect_tags d ON t.ticket_id = d.ticket_id
        WHERE t.order_id = '{showcase_oid}'
        GROUP BY t.ticket_id
        ORDER BY t.created_at ASC
    """)

    # Chapter 3 Practice Queries
    ch3_null_phone_count = conn.execute(
        "SELECT COUNT(*) FROM customers WHERE phone_number IS NULL"
    ).fetchone()[0]
    ch3_null_phone_sample = fetch_dicts(conn, """
        SELECT customer_id, full_name, email_id, city, loyalty_tier
        FROM customers
        WHERE phone_number IS NULL
        ORDER BY customer_id
        LIMIT 5
    """)
    ch3_counts_comparison = fetch_dicts(conn, """
        SELECT
            COUNT(*)                          AS total_review_rows,
            COUNT(triggered_rule_id)          AS reviews_with_rule,
            COUNT(DISTINCT triggered_rule_id) AS distinct_rules_triggered,
            COUNT(DISTINCT ticket_id)         AS distinct_tickets_reviewed
        FROM ticket_qa_reviews
    """)[0]
    ch3_distinct_city_tiers = conn.execute(
        "SELECT COUNT(*) FROM (SELECT DISTINCT city, loyalty_tier FROM customers)"
    ).fetchone()[0]
    ch3_distinct_city_tier_sample = fetch_dicts(conn, """
        SELECT DISTINCT city, loyalty_tier
        FROM customers
        ORDER BY city ASC, loyalty_tier ASC
        LIMIT 8
    """)
    ch3_like_upi_count = conn.execute(
        "SELECT COUNT(*) FROM helpdesk_tickets WHERE customer_message LIKE '%UPI%'"
    ).fetchone()[0]
    ch3_like_upi_sample = fetch_dicts(conn, """
        SELECT ticket_id, order_id, channel, ticket_status, customer_message
        FROM helpdesk_tickets
        WHERE customer_message LIKE '%UPI%'
        ORDER BY created_at DESC, ticket_id DESC
        LIMIT 5
    """)

    # Extra data shape stats useful for textbook callouts
    ticket_status_counts = fetch_dicts(conn, """
        SELECT ticket_status, COUNT(*) AS cnt
        FROM helpdesk_tickets
        GROUP BY ticket_status
        ORDER BY cnt DESC
    """)
    null_delivery_count = conn.execute(
        "SELECT COUNT(*) FROM shop_orders WHERE delivery_date IS NULL"
    ).fetchone()[0]
    null_resolved_count = conn.execute(
        "SELECT COUNT(*) FROM helpdesk_tickets WHERE resolved_at IS NULL"
    ).fetchone()[0]
    multi_ticket_order_count = conn.execute("""
        SELECT COUNT(*) FROM (
            SELECT order_id FROM helpdesk_tickets GROUP BY order_id HAVING COUNT(*) > 1
        )
    """).fetchone()[0]
    distinct_orders_with_tickets = conn.execute(
        "SELECT COUNT(DISTINCT order_id) FROM helpdesk_tickets"
    ).fetchone()[0]
    all_defect_counts = fetch_dicts(conn, """
        SELECT defect_category, COUNT(*) AS tag_count
        FROM defect_tags
        GROUP BY defect_category
        ORDER BY tag_count DESC
    """)

    # Labs 1-5 Exact Query Outputs
    lab1 = fetch_dicts(conn, """
        SELECT ticket_id, order_id, channel, priority, created_at, customer_message
        FROM helpdesk_tickets
        WHERE ticket_status = 'OPEN'
        ORDER BY created_at DESC, ticket_id DESC
        LIMIT 10
    """)
    lab2 = fetch_dicts(conn, """
        SELECT payment_method,
               COUNT(*) AS order_count,
               ROUND(SUM(order_amount_inr), 2) AS total_inr
        FROM shop_orders
        GROUP BY payment_method
        ORDER BY order_count DESC
    """)
    lab3 = fetch_dicts(conn, """
        SELECT defect_category, COUNT(*) AS tag_count
        FROM defect_tags
        GROUP BY defect_category
        HAVING COUNT(*) > 800
        ORDER BY tag_count DESC
    """)
    lab4 = fetch_dicts(conn, """
        SELECT reviewer_role,
               COUNT(*) AS total_reviews,
               COUNT(DISTINCT ticket_id) AS distinct_tickets,
               ROUND(AVG(handling_minutes), 2) AS avg_handling_minutes
        FROM ticket_qa_reviews
        GROUP BY reviewer_role
        ORDER BY total_reviews DESC
    """)
    lab5_count = conn.execute(
        "SELECT COUNT(*) FROM ticket_qa_reviews WHERE triggered_rule_id = 'POL-007'"
    ).fetchone()[0]
    lab5_rows = fetch_dicts(conn, """
        SELECT review_id, ticket_id, decision, reviewed_at
        FROM ticket_qa_reviews
        WHERE triggered_rule_id = 'POL-007'
        ORDER BY reviewed_at DESC, review_id DESC
    """)

    # Mechanical regression assertions for textbook-cited sample values & fan-out
    expected_hash_prefixes = {
        "CUST-00001": "9c49f2472446",
        "CUST-00002": "c5854ff78fce",
        "CUST-00003": "043bd4bb40da",
        "CUST-00004": "f47740f144b5",
        "CUST-00025": "84ad6b567e24",
    }
    actual_hash_prefixes = {}
    for cid, expected_prefix in expected_hash_prefixes.items():
        pwd_hash = conn.execute(
            "SELECT pwd_hash FROM customers WHERE customer_id = ?", (cid,)
        ).fetchone()[0]
        assert pwd_hash.startswith(expected_prefix), (
            f"{cid} pwd_hash mismatch: {pwd_hash[:12]} != {expected_prefix}"
        )
        actual_hash_prefixes[cid] = pwd_hash[:12]

    first_five_orders = [
        r[0]
        for r in conn.execute(
            "SELECT order_id FROM shop_orders ORDER BY order_id LIMIT 5"
        ).fetchall()
    ]
    assert first_five_orders == [
        "ORD-000001", "ORD-000002", "ORD-000003", "ORD-000004", "ORD-000005"
    ], f"Unexpected first 5 orders: {first_five_orders}"

    assert showcase_oid == "ORD-003254" and len(showcase_tickets) == 4, (
        f"Expected ORD-003254 with 4 tickets, got {showcase_oid} with {len(showcase_tickets)}"
    )

    tkt_1651_msg = conn.execute(
        "SELECT customer_message FROM helpdesk_tickets WHERE ticket_id = 'TKT-001651'"
    ).fetchone()[0]
    assert tkt_1651_msg == "Chino trousers waist tag says 32 but fits closer to 36.", (
        f"Unexpected TKT-001651 message: {tkt_1651_msg!r}"
    )

    pol010_count = conn.execute(
        "SELECT COUNT(*) FROM ticket_qa_reviews WHERE triggered_rule_id = 'POL-010'"
    ).fetchone()[0]
    assert pol010_count == 217, f"Expected POL-010 count 217, got {pol010_count}"

    pol007_fanout = conn.execute("""
        SELECT COUNT(*), COUNT(DISTINCT r.review_id), COUNT(DISTINCT r.ticket_id)
        FROM ticket_qa_reviews r
        JOIN defect_tags d ON r.ticket_id = d.ticket_id
        WHERE r.triggered_rule_id = 'POL-007'
    """).fetchone()
    assert pol007_fanout == (200, 152, 148), f"Unexpected POL-007 fan-out: {pol007_fanout}"

    pol007_damaged_fanout = conn.execute("""
        SELECT COUNT(*), COUNT(DISTINCT r.review_id), COUNT(DISTINCT r.ticket_id)
        FROM ticket_qa_reviews r
        JOIN defect_tags d ON r.ticket_id = d.ticket_id
        WHERE r.triggered_rule_id = 'POL-007' AND d.defect_category = 'DAMAGED_ITEM'
    """).fetchone()
    assert pol007_damaged_fanout == (54, 51, 49), (
        f"Unexpected POL-007 DAMAGED_ITEM fan-out: {pol007_damaged_fanout}"
    )

    # Preview of JOIN for Lab 6 explanation (POL-007 + defect_category breakdown)
    lab6_join_preview = fetch_dicts(conn, """
        SELECT d.defect_category, COUNT(*) AS pol_007_tag_hits
        FROM ticket_qa_reviews r
        JOIN defect_tags d ON r.ticket_id = d.ticket_id
        WHERE r.triggered_rule_id = 'POL-007'
        GROUP BY d.defect_category
        ORDER BY pol_007_tag_hits DESC
        LIMIT 5
    """)

    # Sample rows from core tables for Chapter 1/2 illustrations
    sample_customers = fetch_dicts(conn, """
        SELECT customer_id, full_name, email_id, phone_number, city, signup_date, loyalty_tier
        FROM customers ORDER BY customer_id LIMIT 5
    """)
    sample_orders = fetch_dicts(conn, """
        SELECT order_id, customer_id, order_date, delivery_date, order_status, payment_method, payment_status, order_amount_inr
        FROM shop_orders ORDER BY order_id LIMIT 5
    """)
    sample_policy_rules = fetch_dicts(conn, "SELECT * FROM policy_rules ORDER BY rule_id")

    orig = verify_data_hygiene()
    assert not orig["forbidden_term_hits"], f"Hygiene check failed: {orig['forbidden_term_hits']}"

    results = {
        "dataset_name": "BazaarPulse Support Lab",
        "repo_url": "https://github.com/AzDevops143/-bazaarpulse-sql-lab",
        "seed": 20261227,
        "integrity_checks": {
            "foreign_key_errors": len(fk_errors),
            "order_amount_mismatches": amt_mismatch,
            "ticket_customer_mismatches": cust_mismatch,
            "seed_sql_row_count_match": seed_row_lines == total_rows,
            "verified_pwd_hash_prefixes": actual_hash_prefixes,
            "pol_010_inactive_rule_fires": pol010_count,
            "pol_007_join_fanout": {
                "join_rows": pol007_fanout[0],
                "distinct_reviews": pol007_fanout[1],
                "distinct_tickets": pol007_fanout[2],
                "damaged_item": {
                    "join_rows": pol007_damaged_fanout[0],
                    "distinct_reviews": pol007_damaged_fanout[1],
                    "distinct_tickets": pol007_damaged_fanout[2],
                },
            },
            "hygiene_check": orig,
        },
        "table_row_counts": row_counts,
        "total_rows": total_rows,
        "data_profile": {
            "distinct_orders_with_tickets": distinct_orders_with_tickets,
            "multi_ticket_orders": multi_ticket_order_count,
            "orders_with_null_delivery_date": null_delivery_count,
            "tickets_with_null_resolved_at": null_resolved_count,
            "ticket_status_counts": ticket_status_counts,
            "all_defect_category_counts": all_defect_counts,
        },
        "showcase_multi_ticket_order": {
            "order": multi_ticket_summary[0],
            "tickets": showcase_tickets,
            "other_top_multi_ticket_orders": multi_ticket_summary[1:],
        },
        "sample_rows": {
            "customers": sample_customers,
            "shop_orders": sample_orders,
            "policy_rules": sample_policy_rules,
        },
        "chapter3_practice": {
            "practice1_null_phone_count": ch3_null_phone_count,
            "practice1_null_phone_sample": ch3_null_phone_sample,
            "practice2_counts_comparison": ch3_counts_comparison,
            "practice3_distinct_city_tiers_count": ch3_distinct_city_tiers,
            "practice3_distinct_city_tiers_sample": ch3_distinct_city_tier_sample,
            "practice4_like_upi_count": ch3_like_upi_count,
            "practice4_like_upi_sample": ch3_like_upi_sample,
        },
        "labs": {
            "lab1_top10_open_tickets": lab1,
            "lab2_payment_method_counts": lab2,
            "lab3_defects_over_800": lab3,
            "lab4_reviewer_role_metrics": lab4,
            "lab5_pol_007_count": lab5_count,
            "lab5_pol_007_top10_rows": lab5_rows[:10],
            "lab5_pol_007_oldest_row": lab5_rows[-1],
            "lab6_join_preview_top5": lab6_join_preview,
        },
    }

    out_path = DOCS_DIR / "verified_results.json"
    out_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"All integrity checks passed! Total rows: {total_rows:,}")
    print(f"Saved verified results to {out_path}")
    print(f"Showcase multi-ticket order: {showcase_oid} ({multi_ticket_summary[0]['ticket_count']} tickets)")
    print(f"Lab 1 OPEN rows returned: {len(lab1)}")
    print(f"Lab 3 categories > 800: {[(r['defect_category'], r['tag_count']) for r in lab3]}")
    print(f"Lab 4 reviewer roles: {len(lab4)}")
    print(f"Lab 5 POL-007 count: {lab5_count}")


if __name__ == "__main__":
    main()
