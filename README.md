# BazaarPulse Support Lab

**Author:** Charantej

![MySQL 8.0 CI](https://github.com/AzDevops143/bazaarpulse-sql-lab/actions/workflows/mysql8-ci.yml/badge.svg)
![MySQL 8.0+](https://img.shields.io/badge/MySQL-8.0%2B-00758F?style=flat-square&logo=mysql&logoColor=white)
![Rows 31,012](https://img.shields.io/badge/Rows-31%2C012-2563EB?style=flat-square)
![Synthetic Data](https://img.shields.io/badge/Data-100%25%20Synthetic-16A34A?style=flat-square)

A **MySQL 8 + CSV SQL practice repository** with a synthetic Indian D2C marketplace and customer-support dataset (**31,012 rows** across 7 normalized relational tables).

Built for practicing real-world SQL foundations — relational keys, `NULL` semantics, filtering, `DISTINCT`, `LIKE`, grouping, `HAVING`, grain checks with `COUNT(DISTINCT ...)`, and evidence audits — without bloated imports or proprietary data.

---

## Repository Layout

```text
bazaarpulse-sql-lab/
├── data/                        # 7 normalized UTF-8 CSV files (31,012 rows)
│   ├── customers.csv            #   2,000 rows
│   ├── shop_orders.csv          #   6,000 rows
│   ├── order_items.csv          #   9,000 rows
│   ├── policy_rules.csv         #      12 rows (POL-001 .. POL-012)
│   ├── helpdesk_tickets.csv     #   4,500 rows
│   ├── defect_tags.csv          #   6,000 rows
│   └── ticket_qa_reviews.csv    #   3,500 rows
├── sql/
│   ├── 01_schema.sql            # MySQL 8 DDL (PK, FK, UNIQUE, CHECK, indexes)
│   ├── 02_seed_data.sql         # Batched INSERTs (200 rows/statement, Workbench-safe)
│   ├── 02_load_csv_mysql.sql    # Fast LOAD DATA LOCAL INFILE alternative
│   ├── 03_challenge_queries.sql # Phase 1: 6 SQL challenge lab prompts + hints
│   └── 04_solutions.sql         # Phase 1: 4 practice queries + verified solutions
├── phase2/
│   ├── 01_war_room_prompts.sql  # Phase 2: 5 Brutal FDE War Rooms + W1–W3 stretch prompts
│   └── 02_war_room_solutions.sql# Phase 2: MySQL 8 JOIN/CTE/Window solutions + naive traps
├── phase3/
│   ├── 01_indexes_explain.sql   # Phase 3: SARGability, Leftmost Prefix, Covering & EXPLAIN
│   ├── 02_data_quality_gates.sql# Phase 3: Automated DQ-01..DQ-12 invariant & warning gates
│   ├── 03_transactions_locking.sql # Phase 3: refund_ledger, FOR UPDATE, isolation & deadlocks
│   ├── 04_fire_drills_prompts.sql  # Phase 3: 8 PagerDuty Fire Drills (FD1–FD8) + P1–P3
│   ├── 05_fire_drills_solutions.sql# Phase 3: Recursive CTE, cohorts, JSON, SCD2, chunking & window
│   └── 06_scd2_outbox_views.sql    # Phase 3: SCD Type 2, analytical VIEW, rollup & Outbox CDC
├── phase4/
│   ├── 01_zero_downtime_and_pitr.sql # Phase 4: Online DDL, Expand-and-Contract, gh-ost & PITR
│   ├── 02_star_schema_olap_merge.sql # Phase 4: Star Schema DDL + idempotent ON DUPLICATE KEY MERGE
│   └── 03_staff_war_rooms.sql        # Phase 4: Staff/Principal War Rooms (SD1–SD3)
├── interview_bank/
│   ├── 01_30_graded_drills_prompts.sql   # 30 graded SQL drills (Q01–Q30) prompts + hints
│   └── 02_30_graded_drills_solutions.sql # Verified MySQL 8 solutions for Q01–Q30
├── scripts/
│   ├── generate_data.py         # Reproducible stdlib-only generator (seed: 20261227)
│   ├── verify_queries.py        # Phase 1 schema, seed-consistency & query verification
│   ├── export_extended_stats.py # Extended stats exporter for handbook deep dives
│   ├── verify_phase2.py         # Phase 2 JOIN/CTE/Window verifier & JSON snapshot
│   ├── verify_phase3.py         # Phase 3 EXPLAIN/DQ/CTE/JSON/Keyset verifier & snapshot
│   ├── verify_phase4.py         # Phase 4 Star Schema, idempotent MERGE & chunk verifier
│   └── verify_interview_bank.py # 30-drill Q01–Q30 + SD4/SD5 verifier & JSON snapshot
├── docs/
│   ├── SCHEMA.md                # Data dictionary & Mermaid ER diagram
│   ├── verified_results.json    # Phase 1 exact verified counts & query outputs
│   ├── extended_verified_stats.json # Deep-dive trace & trap proof snapshots
│   ├── phase2_verified_results.json # Phase 2 exact verified outputs (War Rooms + W1–W3)
│   ├── phase3_verified_results.json # Phase 3 exact verified outputs (Fire Drills + P1–P3)
│   ├── phase4_verified_results.json # Phase 4 exact verified outputs (Star Schema + SD1–SD3)
│   └── interview_bank_verified.json # Verified outputs for all 30 drills (Q01–Q30) + SD4/SD5
└── README.md
```

---

## Quick Start (Choose One)

### Option A: 1-Click in Browser (GitHub Codespaces — Zero Install)
1. Click **`<> Code`** → **`Codespaces`** → **`Create codespace on main`**.
2. Wait ~60s for `.devcontainer/setup_mysql.sh` to auto-install MySQL and load all **31,012 rows**.
3. Open the terminal and run:
   ```bash
   mysql bazaarpulse_lab
   ```

### Option B: Local MySQL Workbench (Windows / macOS)

### Option A — One-Shot SQL Import (Recommended)
1. Open **MySQL Workbench** and connect to your local **MySQL 8** server.
2. Open and execute [`sql/01_schema.sql`](sql/01_schema.sql) to create `bazaarpulse_lab` and all 7 tables.
3. Run [`sql/02_seed_data.sql`](sql/02_seed_data.sql) using **File → Run SQL Script…** (recommended for the **3.31 MB** batched `INSERT` script — avoids Workbench editor lag and imports in a few seconds).
4. Open [`sql/03_challenge_queries.sql`](sql/03_challenge_queries.sql) and solve Labs 1–6 before checking [`sql/04_solutions.sql`](sql/04_solutions.sql).

### Option B — Fast CSV Load (`LOAD DATA LOCAL INFILE`)
1. Execute [`sql/01_schema.sql`](sql/01_schema.sql).
2. In [`sql/02_load_csv_mysql.sql`](sql/02_load_csv_mysql.sql), replace `<PATH_TO_REPO>` with your absolute path using **forward slashes** (`/`, even on Windows — e.g. `D:/NLP/bazaarpulse-sql-lab`). All 7 CSVs use CRLF (`\r\n`) line endings, already configured in the script.
3. If MySQL blocks `local_infile`, run `SET GLOBAL local_infile = 1;` and add `OPT_LOCAL_INFILE=1` in Workbench (**Connection → Advanced → Others**).

### MySQL Workbench Troubleshooting

| Error / Symptom | Likely Cause | Fix |
|---|---|---|
| **Error 1046** (*No database selected*) | Active schema not chosen | Run `USE bazaarpulse_lab;` at the top of your tab (or double-click `bazaarpulse_lab` in the Schemas panel). |
| **Error 1055** (*Incompatible with `ONLY_FULL_GROUP_BY`*) | Non-aggregated column missing from `GROUP BY` | Add every non-aggregated `SELECT` column to `GROUP BY` (unless functionally dependent on a primary/unique key). |
| **Error 1146** (*Table doesn't exist*) | Running queries before schema/seed scripts | Execute `sql/01_schema.sql` first, then `sql/02_seed_data.sql`. |
| **Error 1064** (*SQL syntax error*) | Missing semicolon, typo, or smart quotes | Check the statement right above the highlighted line and replace curly quotes with straight `'...'`. |
| **Error 3948 / 2068** (`local_infile` disabled) | Server or client blocks `LOAD DATA LOCAL INFILE` | Server: `SET GLOBAL local_infile = 1;`. Client: add `OPT_LOCAL_INFILE=1` in Workbench (**Connection → Advanced → Others**) or use `mysql --local-infile=1`. |
| **Editor freezes on `02_seed_data.sql`** | Opening a 3.31 MB file inside the SQL editor | Use **File → Run SQL Script…** instead of pasting or opening it as a query tab. |

### Quick Sanity Check
```sql
USE bazaarpulse_lab;
SELECT 'customers' AS tbl, COUNT(*) AS rows_cnt FROM customers
UNION ALL SELECT 'shop_orders',       COUNT(*) FROM shop_orders
UNION ALL SELECT 'order_items',       COUNT(*) FROM order_items
UNION ALL SELECT 'policy_rules',      COUNT(*) FROM policy_rules
UNION ALL SELECT 'helpdesk_tickets',  COUNT(*) FROM helpdesk_tickets
UNION ALL SELECT 'defect_tags',       COUNT(*) FROM defect_tags
UNION ALL SELECT 'ticket_qa_reviews', COUNT(*) FROM ticket_qa_reviews;
```

Expected total: **31,012 rows**.

---

## The 6 SQL Challenge Labs

| Lab | Topic | Core Question |
|---|---|---|
| **Lab 1** | Live Queue Triage | Fetch the **10 most recently created `OPEN` helpdesk tickets**. |
| **Lab 2** | Checkout Mix & Value | Count orders by `payment_method` ranked most-used first (+ total INR). |
| **Lab 3** | High-Volume Defects | Find `defect_category` values appearing **more than 800 times** in `defect_tags`. |
| **Lab 4** | QA Reviewer Workload | Per `reviewer_role`, report total reviews, distinct reviewed tickets, and average `handling_minutes`. |
| **Lab 5** | Policy Rule Audit | Retrieve and count every review event where `triggered_rule_id = 'POL-007'`, newest first (**152** events). |
| **Lab 6** | Normalization Reasoning | Explain in one crisp sentence why Lab 5 cannot reveal `defect_category` without touching `defect_tags`. |

Full prompts and hints live in [`sql/03_challenge_queries.sql`](sql/03_challenge_queries.sql). Verified MySQL 8 solutions (plus 4 extra practice queries covering `IS NULL`, `COUNT(*)` vs `COUNT(col)` vs `COUNT(DISTINCT col)`, `DISTINCT`, and `LIKE`) live in [`sql/04_solutions.sql`](sql/04_solutions.sql).

---

## Reproducing & Verifying Locally

Requires only Python 3.10+ (standard library, zero third-party packages):

```bash
python scripts/generate_data.py
python scripts/verify_queries.py
```

`verify_queries.py` loads every CSV into an in-memory SQLite database with foreign keys enabled, checks PK/FK/UNIQUE/NOT NULL/CHECK constraints, confirms every `order_amount_inr` matches its `order_items` sum, confirms `sql/02_seed_data.sql` row counts match the CSVs, executes all practice and lab queries, and writes [`docs/verified_results.json`](docs/verified_results.json).

---

## Schema Documentation

See [`docs/SCHEMA.md`](docs/SCHEMA.md) for the full Mermaid ER diagram, table grain definitions, NULL distributions, policy rules table, and secondary index list.

---

## Credits & Synthetic Data Notice

All customer names, emails, phone numbers, SHA-256 dummy password hashes, orders, support messages, defect logs, and QA review events in **BazaarPulse Support Lab** are synthetically generated via [`scripts/generate_data.py`](scripts/generate_data.py) (fixed seed `20261227`). No real customer records are included. The multi-table retail-operations domain is inspired by public e-commerce benchmarks such as Olist.
