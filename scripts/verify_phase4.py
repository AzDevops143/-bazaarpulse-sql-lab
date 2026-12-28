#!/usr/bin/env python3
"""Verify BazaarPulse Support Lab Phase 4 Star Schema, MERGE idempotency, and chunks.

Loads data/*.csv into an in-memory SQLite database, builds dim_customers,
dim_date, and fact_orders, runs the idempotent UPSERT/MERGE TWICE to prove
zero duplication, verifies the 6 x 1,000-row backfill chunks for shop_orders,
checks all phase4/*.sql files exist, and writes docs/phase4_verified_results.json.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
PHASE4_DIR = ROOT / "phase4"

SQLITE_OLTP = """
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
"""

SQLITE_OLAP = """
CREATE TABLE dim_customers (
    customer_id  TEXT PRIMARY KEY,
    full_name    TEXT NOT NULL,
    city         TEXT NOT NULL,
    loyalty_tier TEXT NOT NULL,
    tier_code    TEXT NOT NULL,
    signup_date  TEXT NOT NULL
);

CREATE TABLE dim_date (
    date_key      INTEGER PRIMARY KEY,
    calendar_date TEXT NOT NULL UNIQUE,
    cal_year      INTEGER NOT NULL,
    cal_quarter   INTEGER NOT NULL,
    cal_month     INTEGER NOT NULL,
    cal_day       INTEGER NOT NULL,
    is_weekend    INTEGER NOT NULL
);

CREATE TABLE fact_orders (
    order_id         TEXT PRIMARY KEY,
    customer_id      TEXT NOT NULL REFERENCES dim_customers(customer_id),
    order_date_key   INTEGER NOT NULL REFERENCES dim_date(date_key),
    order_date       TEXT NOT NULL,
    delivery_date    TEXT,
    order_status     TEXT NOT NULL,
    payment_method   TEXT NOT NULL,
    payment_status   TEXT NOT NULL,
    order_amount_inr REAL NOT NULL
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


def run_idempotent_merge(conn: sqlite3.Connection) -> None:
    conn.execute("""
        INSERT INTO dim_customers (customer_id, full_name, city, loyalty_tier, tier_code, signup_date)
        SELECT customer_id, full_name, city, loyalty_tier,
               CASE loyalty_tier
                   WHEN 'Standard' THEN 'STD'
                   WHEN 'Silver'   THEN 'SLV'
                   WHEN 'Gold'     THEN 'GLD'
                   WHEN 'Platinum' THEN 'PLT'
               END,
               signup_date
        FROM customers
        WHERE 1 = 1
        ON CONFLICT(customer_id) DO UPDATE SET
            full_name    = excluded.full_name,
            city         = excluded.city,
            loyalty_tier = excluded.loyalty_tier,
            tier_code    = excluded.tier_code,
            signup_date  = excluded.signup_date
    """)
    conn.execute("""
        INSERT INTO dim_date (date_key, calendar_date, cal_year, cal_quarter, cal_month, cal_day, is_weekend)
        SELECT DISTINCT
            CAST(strftime('%Y%m%d', order_date) AS INTEGER),
            order_date,
            CAST(strftime('%Y', order_date) AS INTEGER),
            ((CAST(strftime('%m', order_date) AS INTEGER) - 1) / 3) + 1,
            CAST(strftime('%m', order_date) AS INTEGER),
            CAST(strftime('%d', order_date) AS INTEGER),
            CASE WHEN strftime('%w', order_date) IN ('0', '6') THEN 1 ELSE 0 END
        FROM shop_orders
        WHERE 1 = 1
        ON CONFLICT(date_key) DO UPDATE SET
            cal_year    = excluded.cal_year,
            cal_quarter = excluded.cal_quarter,
            cal_month   = excluded.cal_month,
            cal_day     = excluded.cal_day,
            is_weekend  = excluded.is_weekend
    """)
    conn.execute("""
        INSERT INTO fact_orders
            (order_id, customer_id, order_date_key, order_date, delivery_date,
             order_status, payment_method, payment_status, order_amount_inr)
        SELECT
            order_id,
            customer_id,
            CAST(strftime('%Y%m%d', order_date) AS INTEGER),
            order_date,
            delivery_date,
            order_status,
            payment_method,
            payment_status,
            order_amount_inr
        FROM shop_orders
        WHERE 1 = 1
        ON CONFLICT(order_id) DO UPDATE SET
            customer_id      = excluded.customer_id,
            order_date_key   = excluded.order_date_key,
            order_date       = excluded.order_date,
            delivery_date    = excluded.delivery_date,
            order_status     = excluded.order_status,
            payment_method   = excluded.payment_method,
            payment_status   = excluded.payment_status,
            order_amount_inr = excluded.order_amount_inr
    """)


def snapshot_fact(conn: sqlite3.Connection) -> dict:
    return fetch_dicts(conn, """
        SELECT
            (SELECT COUNT(*) FROM dim_customers) AS dim_customers_rows,
            (SELECT COUNT(*) FROM dim_date) AS dim_date_rows,
            (SELECT COUNT(*) FROM fact_orders) AS fact_orders_rows,
            (SELECT COUNT(DISTINCT customer_id) FROM fact_orders) AS active_ordering_customers,
            (SELECT COUNT(DISTINCT c.city) FROM fact_orders f JOIN dim_customers c ON f.customer_id = c.customer_id) AS distinct_cities,
            (SELECT ROUND(SUM(order_amount_inr), 2) FROM fact_orders) AS total_inr
    """)[0]


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    for name in (
        "01_zero_downtime_and_pitr.sql",
        "02_star_schema_olap_merge.sql",
        "03_staff_war_rooms.sql",
    ):
        assert (PHASE4_DIR / name).is_file(), f"Missing phase4/{name}"

    conn = sqlite3.connect(":memory:")
    conn.executescript(SQLITE_OLTP)
    conn.executescript(SQLITE_OLAP)
    conn.execute("PRAGMA foreign_keys = ON;")

    cust_rows = load_csv(conn, "customers", {})
    ord_rows = load_csv(conn, "shop_orders", {"order_amount_inr": float})
    assert cust_rows == 2000 and ord_rows == 6000

    # Run idempotent MERGE TWICE to verify zero duplication
    run_idempotent_merge(conn)
    run1 = snapshot_fact(conn)
    run_idempotent_merge(conn)
    run2 = snapshot_fact(conn)
    assert not conn.execute("PRAGMA foreign_key_check;").fetchall()
    assert run1 == run2, f"Non-idempotent MERGE! run1={run1}, run2={run2}"
    assert run2["fact_orders_rows"] == 6000
    assert run2["total_inr"] == 18118148.0
    assert run2["active_ordering_customers"] == 1850
    assert run2["distinct_cities"] == 10

    # Tier code backfill distribution
    tier_code_dist = fetch_dicts(conn, """
        SELECT loyalty_tier, tier_code, COUNT(*) AS customer_count
        FROM dim_customers
        GROUP BY loyalty_tier, tier_code
        ORDER BY customer_count DESC
    """)

    # SD2: 6 x 1,000-row PK backfill chunks
    backfill_chunks = fetch_dicts(conn, """
        WITH numbered_orders AS (
            SELECT order_id, order_amount_inr,
                   ((ROW_NUMBER() OVER (ORDER BY order_id ASC) - 1) / 1000) + 1 AS chunk_no
            FROM shop_orders
        )
        SELECT chunk_no, COUNT(*) AS rows_in_chunk,
               MIN(order_id) AS start_order_id, MAX(order_id) AS end_order_id,
               ROUND(SUM(order_amount_inr), 2) AS chunk_inr
        FROM numbered_orders
        GROUP BY chunk_no
        ORDER BY chunk_no ASC
    """)
    assert len(backfill_chunks) == 6
    assert all(c["rows_in_chunk"] == 1000 for c in backfill_chunks)
    assert round(sum(c["chunk_inr"] for c in backfill_chunks), 2) == 18118148.0

    # SD3: City-wise OLAP Star Schema rollup
    city_olap = fetch_dicts(conn, """
        SELECT c.city,
               COUNT(f.order_id) AS fact_orders,
               COUNT(DISTINCT f.customer_id) AS active_customers,
               ROUND(SUM(f.order_amount_inr), 2) AS total_inr
        FROM fact_orders f
        INNER JOIN dim_customers c ON f.customer_id = c.customer_id
        GROUP BY c.city
        ORDER BY total_inr DESC, c.city ASC
    """)

    # Weekend vs weekday split using dim_date
    weekend_split = fetch_dicts(conn, """
        SELECT CASE WHEN d.is_weekend = 1 THEN 'Weekend' ELSE 'Weekday' END AS day_type,
               COUNT(f.order_id) AS order_count,
               ROUND(SUM(f.order_amount_inr), 2) AS total_inr
        FROM fact_orders f
        INNER JOIN dim_date d ON f.order_date_key = d.date_key
        GROUP BY d.is_weekend
        ORDER BY d.is_weekend ASC
    """)

    payload = {
        "dataset_name": "BazaarPulse Support Lab — Phase 4",
        "repo_url": "https://github.com/AzDevops143/-bazaarpulse-sql-lab",
        "seed": 20261227,
        "idempotent_merge_check": {
            "run_1": run1,
            "run_2": run2,
            "idempotent_exact_match": run1 == run2,
        },
        "expand_contract_tier_code_dist": tier_code_dist,
        "sd2_backfill_chunks_1000": backfill_chunks,
        "sd3_city_olap_rollup": city_olap,
        "weekend_vs_weekday_split": weekend_split,
    }

    out_path = DOCS_DIR / "phase4_verified_results.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"All Phase 4 checks passed! Wrote {out_path} ({out_path.stat().st_size:,} bytes)")
    print(f"Idempotent MERGE (2x identical): {run2}")
    print(f"Tier codes: {[(r['tier_code'], r['customer_count']) for r in tier_code_dist]}")
    print(f"SD2 chunks: {len(backfill_chunks)} x 1,000 rows, total INR={sum(c['chunk_inr'] for c in backfill_chunks):,.2f}")
    print(f"SD3 top 3 cities: {[(r['city'], r['fact_orders'], r['total_inr']) for r in city_olap[:3]]}")
    print(f"Weekend split: {weekend_split}")


if __name__ == "__main__":
    main()
