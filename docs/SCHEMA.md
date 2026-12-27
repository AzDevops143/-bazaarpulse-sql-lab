# BazaarPulse Support Lab — Schema & Data Dictionary

This document describes the normalized **MySQL 8** relational schema for **BazaarPulse Support Lab** (`bazaarpulse_lab`), a 100% synthetic Indian D2C marketplace and customer-support operations dataset (**31,012 total rows** across 7 tables, deterministic seed `20261227`).

## Entity-Relationship Diagram

```mermaid
erDiagram
    customers ||--o{ shop_orders : "places"
    customers ||--o{ helpdesk_tickets : "raises"
    shop_orders ||--|{ order_items : "contains"
    shop_orders ||--o{ helpdesk_tickets : "triggers"
    helpdesk_tickets ||--|{ defect_tags : "tagged_with"
    helpdesk_tickets ||--o{ ticket_qa_reviews : "reviewed_in"
    policy_rules ||--o{ ticket_qa_reviews : "fires_on"

    customers {
        VARCHAR_12 customer_id PK
        VARCHAR_100 full_name
        VARCHAR_160 email_id UK "NOT NULL"
        VARCHAR_20 phone_number UK "NULL allowed (110 rows)"
        VARCHAR_40 city
        DATE signup_date
        ENUM loyalty_tier "Standard/Silver/Gold/Platinum"
        CHAR_64 pwd_hash "SHA-256 hex digest"
    }

    shop_orders {
        VARCHAR_12 order_id PK
        VARCHAR_12 customer_id FK
        DATE order_date
        DATE delivery_date "NULL allowed (1,444 rows)"
        ENUM order_status "DELIVERED/SHIPPED/PROCESSING/CANCELLED/RETURNED"
        ENUM payment_method "UPI/COD/CREDIT_CARD/DEBIT_CARD/NETBANKING/WALLET"
        ENUM payment_status "PAID/PENDING/FAILED/REFUNDED"
        DECIMAL_10_2 order_amount_inr "Equals sum of order_items"
    }

    order_items {
        VARCHAR_12 order_item_id PK
        VARCHAR_12 order_id FK
        VARCHAR_100 product_name
        ENUM category "Electronics/Apparel/Home & Kitchen/Beauty/Books/Fitness"
        SMALLINT quantity "CHECK > 0"
        DECIMAL_10_2 unit_price_inr "CHECK > 0"
    }

    policy_rules {
        VARCHAR_10 rule_id PK "POL-001..POL-012"
        VARCHAR_100 rule_name
        ENUM severity "LOW/MEDIUM/HIGH/CRITICAL"
        SMALLINT sla_hours "CHECK > 0"
        TINYINT_1 active_flag "0 or 1"
    }

    helpdesk_tickets {
        VARCHAR_12 ticket_id PK
        VARCHAR_12 order_id FK "569 orders have 2+ tickets"
        VARCHAR_12 customer_id FK
        ENUM channel "APP_CHAT/EMAIL/PHONE/WHATSAPP"
        ENUM ticket_status "OPEN/IN_PROGRESS/ESCALATED/RESOLVED/CLOSED"
        ENUM priority "LOW/MEDIUM/HIGH/URGENT"
        VARCHAR_300 customer_message
        DATETIME created_at
        DATETIME resolved_at "NULL allowed (1,121 rows)"
    }

    defect_tags {
        VARCHAR_12 tag_id PK
        VARCHAR_12 ticket_id FK
        ENUM defect_category "8 categories"
        ENUM detected_by "CUSTOMER/QA_BOT/WAREHOUSE_SCAN"
        DATETIME logged_at
    }

    ticket_qa_reviews {
        VARCHAR_12 review_id PK
        VARCHAR_12 ticket_id FK "750 repeat review events"
        ENUM reviewer_role "L1_AGENT/L2_SPECIALIST/TEAM_LEAD/QA_AUDITOR"
        VARCHAR_10 triggered_rule_id FK "NULL allowed (1,131 rows)"
        ENUM decision "APPROVED/ESCALATED/NEEDS_INFO/REJECTED"
        DECIMAL_5_1 handling_minutes "CHECK >= 0"
        DATETIME reviewed_at
    }
```

## Table Inventory

| Table | Rows | Grain (One Row Represents...) | Primary Key | Foreign Keys |
|---|---:|---|---|---|
| `customers` | 2,000 | One registered shopper | `customer_id` | — |
| `shop_orders` | 6,000 | One marketplace checkout order | `order_id` | `customer_id -> customers` |
| `order_items` | 9,000 | One SKU line inside an order | `order_item_id` | `order_id -> shop_orders` |
| `policy_rules` | 12 | One automated QA/escalation rule | `rule_id` | — |
| `helpdesk_tickets` | 4,500 | One customer support case | `ticket_id` | `order_id -> shop_orders`, `customer_id -> customers` |
| `defect_tags` | 6,000 | One defect label attached to a ticket | `tag_id` | `ticket_id -> helpdesk_tickets` |
| `ticket_qa_reviews` | 3,500 | One QA/specialist review event | `review_id` | `ticket_id -> helpdesk_tickets`, `triggered_rule_id -> policy_rules` |
| **Total** | **31,012** | | | |

## Key Design Notes

- **Multi-ticket orders:** `helpdesk_tickets` references `order_id` with a many-to-one relationship. Exactly **569 orders** have 2+ tickets (across **3,811** distinct orders with at least one ticket). Showcase example: **`ORD-003254`** (`CUST-00718`, Gurpreet Saxena, Pune, ₹6,898.00) has **4 separate tickets** (`TKT-000244`, `TKT-001561`, `TKT-001483`, `TKT-002748`).
- **Repeat QA reviews:** `ticket_qa_reviews` contains **3,500** review events across **2,750** distinct tickets, so `COUNT(*)` is intentionally greater than `COUNT(DISTINCT ticket_id)` for every `reviewer_role`.
- **Realistic NULLs for SQL practice:**
  - `customers.phone_number`: **110** NULL rows
  - `shop_orders.delivery_date`: **1,444** NULL rows (processing/shipped/cancelled orders)
  - `helpdesk_tickets.resolved_at`: **1,121** NULL rows (open, in-progress, and most escalated tickets)
  - `ticket_qa_reviews.triggered_rule_id`: **1,131** NULL rows (manual reviews with no rule fired)
- **Financial consistency:** Every `shop_orders.order_amount_inr` equals `SUM(quantity * unit_price_inr)` of its matching `order_items` rows (verified with zero mismatches).
- **Security hygiene:** `customers.pwd_hash` stores synthetic 64-character SHA-256 hex digests — never plaintext passwords.

## Policy Rules (`POL-001` to `POL-012`)

| `rule_id` | `rule_name` | `severity` | `sla_hours` | `active_flag` |
|---|---|---|---:|---:|
| `POL-001` | Late Delivery Auto-Credit Check | LOW | 48 | 1 |
| `POL-002` | Address Re-Verification Trigger | LOW | 36 | 1 |
| `POL-003` | Missing Accessory Photo Verification | MEDIUM | 24 | 1 |
| `POL-004` | Size Exchange Inventory Hold | LOW | 48 | 1 |
| `POL-005` | Duplicate Charge Reconciliation | HIGH | 12 | 1 |
| `POL-006` | Packaging Tamper Evidence Audit | HIGH | 16 | 1 |
| **`POL-007`** | **High-Value Damage Auto-Escalation** | **CRITICAL** | **4** | **1** |
| `POL-008` | COD Refund Bank Detail Gate | MEDIUM | 24 | 1 |
| `POL-009` | Repeat Defect Merchant Penalty | HIGH | 8 | 1 |
| `POL-010` | Expired Coupon Adjustment Review | LOW | 72 | 0 |
| `POL-011` | Counterfeit Suspicion Quarantine | CRITICAL | 6 | 1 |
| `POL-012` | SLA Breach Supervisor Alert | MEDIUM | 12 | 1 |

## Defect Category Distribution (`defect_tags`)

| `defect_category` | Row Count | `> 800`? |
|---|---:|---|
| `LATE_DELIVERY` | 1,280 | Yes |
| `DAMAGED_ITEM` | 1,090 | Yes |
| `REFUND_DELAY` | 910 | Yes |
| `MISSING_PART` | 710 | No |
| `WRONG_SIZE` | 610 | No |
| `BILLING_ERROR` | 530 | No |
| `PACKAGING_ISSUE` | 460 | No |
| `QUALITY_MISMATCH` | 410 | No |

## Secondary Indexes (MySQL 8)

Defined in [`sql/01_schema.sql`](../sql/01_schema.sql):
- `idx_orders_customer`, `idx_orders_payment_method`, `idx_orders_status`
- `idx_items_order`
- `idx_tickets_order`, `idx_tickets_status_created`
- `idx_tags_category`, `idx_tags_ticket`
- `idx_reviews_rule_reviewed`, `idx_reviews_role`
