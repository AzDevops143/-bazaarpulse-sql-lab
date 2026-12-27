#!/usr/bin/env python3
"""Generate the BazaarPulse Support Lab synthetic relational dataset.

Creates:
- data/*.csv                  (7 normalized tables, ~31,012 rows total)
- sql/01_schema.sql           (MySQL 8 DDL with PK, FK, UNIQUE, CHECK, indexes)
- sql/02_seed_data.sql        (batched INSERT statements, 200 rows per batch)
- sql/02_load_csv_mysql.sql   (LOAD DATA LOCAL INFILE script with NULL handling)

100% Python standard library and deterministic (fixed random seed).
"""

from __future__ import annotations

import csv
import hashlib
import random
from datetime import datetime, timedelta
from pathlib import Path

SEED = 20261227
BATCH_SIZE = 200
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SQL_DIR = ROOT / "sql"

# Optional local-only guard hook (kept empty in public repo)
BANNED_TERMS: tuple[str, ...] = ()

# Synthetic Indian first and last names (carefully vetted: zero banned substrings)
FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Krishna",
    "Ishaan", "Kabir", "Rohan", "Karthik", "Nikhil", "Siddharth", "Pranav", "Varun",
    "Tanmay", "Devansh", "Aryan", "Manish", "Gaurav", "Deepak", "Sandeep", "Rajesh",
    "Vikram", "Suresh", "Ramesh", "Ashwin", "Kiran", "Nitin", "Anirudh", "Tejas",
    "Shashank", "Abhishek", "Akash", "Mayank", "Tarun", "Pavan", "Naveen", "Dinesh",
    "Ananya", "Diya", "Saanvi", "Aadhya", "Kavya", "Meera", "Neha", "Pooja",
    "Priya", "Shruti", "Sneha", "Swati", "Tanvi", "Divya", "Ishita", "Nandini",
    "Riya", "Sakshi", "Aishwarya", "Bhavna", "Chaitra", "Deepika", "Gayatri", "Hema",
    "Keerthi", "Lakshmi", "Madhuri", "Nikita", "Pallavi", "Rashmi", "Revathi", "Sandhya",
    "Shilpa", "Sowmya", "Vaishali", "Vidya", "Yamini", "Zoya", "Farhan", "Imran",
    "Salman", "Tariq", "Zaid", "Amina", "Fatima", "Nadia", "Sana", "Yasmin",
    "Gurpreet", "Simran", "Jasleen", "Manpreet", "Alistair", "Clara", "Lydia", "Samuel",
    "Arvind", "Balaji", "Chetan", "Girish", "Hemant", "Jatin", "Kishore", "Lokesh",
    "Mohan", "Narayan", "Omkar", "Prakash", "Raghav", "Sanjay", "Uday", "Venkat",
]

LAST_NAMES = [
    "Nair", "Iyer", "Menon", "Reddy", "Rao", "Pillai", "Kulkarni", "Deshmukh",
    "Joshi", "Patel", "Shah", "Mehta", "Desai", "Bhat", "Shetty", "Hegde",
    "Verma", "Sharma", "Gupta", "Agarwal", "Bansal", "Mittal", "Singhal", "Jain",
    "Choudhary", "Yadav", "Tiwari", "Pandey", "Mishra", "Dubey", "Shukla", "Saxena",
    "Srivastava", "Sinha", "Banerjee", "Chatterjee", "Mukherjee", "Bose", "Sen", "Das",
    "Ghosh", "Dutta", "Roy", "Sarkar", "Subramanian", "Krishnan", "Venkataraman", "Natarajan",
    "Srinivasan", "Murthy", "Gowda", "Patil", "Kale", "Gokhale", "Apte", "Chavan",
    "Pawar", "Sawant", "Naidu", "Chauhan", "Rathore", "Shekhawat", "Solanki", "Kothari",
    "Malhotra", "Kapoor", "Khanna", "Tandon", "Arora", "Sethi", "Bhatia", "Chopra",
    "Sodhi", "Gill", "Sandhu", "Dhillon", "Sidhu", "Grewal", "Bedi", "Kohli",
    "Khan", "Siddiqui", "Ansari", "Qureshi", "Mirza", "Shaikh", "Syed", "Fernandes",
    "D'Souza", "Pereira", "Lobo", "Thomas", "Mathew", "Kurian", "Varghese", "George",
]

CITIES = [
    ("Bengaluru", 0.18),
    ("Mumbai", 0.15),
    ("Hyderabad", 0.13),
    ("Pune", 0.10),
    ("Delhi NCR", 0.14),
    ("Chennai", 0.09),
    ("Kolkata", 0.07),
    ("Kochi", 0.05),
    ("Jaipur", 0.05),
    ("Ahmedabad", 0.04),
]

EMAIL_DOMAINS = [
    "bazaarmail.in",
    "dakmail.in",
    "deshpost.in",
    "quickinbox.example",
    "maildesk.example",
]

LOYALTY_TIERS = [
    ("Standard", 0.45),
    ("Silver", 0.28),
    ("Gold", 0.19),
    ("Platinum", 0.08),
]

PAYMENT_METHODS = [
    ("UPI", 0.41),
    ("CREDIT_CARD", 0.19),
    ("COD", 0.17),
    ("DEBIT_CARD", 0.11),
    ("NETBANKING", 0.07),
    ("WALLET", 0.05),
]

CATALOG = [
    # (product_name, category, min_price, max_price)
    ("NoisePulse Wireless Earbuds", "Electronics", 1499, 2999),
    ("AeroCharge 65W GaN Adapter", "Electronics", 1199, 2299),
    ("VoltEdge 20000mAh Power Bank", "Electronics", 1299, 2499),
    ("SonicBeam Bluetooth Speaker", "Electronics", 1899, 3999),
    ("KeyCraft Mechanical Keyboard", "Electronics", 2799, 5499),
    ("SwiftTrack Smart Band", "Electronics", 1699, 3299),
    ("LoomAura Cotton Kurta Set", "Apparel", 899, 2199),
    ("MonsoonShield Rain Jacket", "Apparel", 1499, 2899),
    ("MetroFit Chino Trousers", "Apparel", 999, 1899),
    ("WeaveCraft Linen Shirt", "Apparel", 1099, 2299),
    ("StrideMax Running Sneakers", "Apparel", 1799, 3699),
    ("IndigoLoop Denim Jacket", "Apparel", 1599, 3199),
    ("SteelBrew Stainless Kettle", "Home & Kitchen", 899, 1999),
    ("SpiceVault Brass Masala Box", "Home & Kitchen", 799, 1699),
    ("PureMist Ceramic Diffuser", "Home & Kitchen", 699, 1499),
    ("HeatLock Vacuum Flask 1L", "Home & Kitchen", 599, 1299),
    ("ChefGrid Nonstick Kadhai", "Home & Kitchen", 1199, 2499),
    ("CozyWeave Bamboo Bedsheet", "Home & Kitchen", 1399, 2799),
    ("NeemDew Hydrating Face Wash", "Beauty", 299, 599),
    ("SaffronGlow Night Serum", "Beauty", 549, 1199),
    ("SunVeil SPF 50 Gel", "Beauty", 399, 799),
    ("Botanica Herbal Hair Oil", "Beauty", 349, 699),
    ("SilkMist Body Lotion 400ml", "Beauty", 449, 899),
    ("SQL Systems Field Guide", "Books", 499, 999),
    ("Designing Data Pipelines", "Books", 699, 1399),
    ("Indian Startup Playbook", "Books", 399, 799),
    ("Practical Python Analytics", "Books", 599, 1199),
    ("Modern Operations Handbook", "Books", 549, 1049),
    ("CoreGrip TPE Yoga Mat", "Fitness", 699, 1499),
    ("FlexBand Resistance Kit", "Fitness", 599, 1299),
    ("IronPulse Adjustable Dumbbells", "Fitness", 1899, 4499),
    ("HydraRun Insulated Shaker", "Fitness", 399, 799),
]

POLICY_RULES = [
    ("POL-001", "Late Delivery Auto-Credit Check", "LOW", 48, 1),
    ("POL-002", "Address Re-Verification Trigger", "LOW", 36, 1),
    ("POL-003", "Missing Accessory Photo Verification", "MEDIUM", 24, 1),
    ("POL-004", "Size Exchange Inventory Hold", "LOW", 48, 1),
    ("POL-005", "Duplicate Charge Reconciliation", "HIGH", 12, 1),
    ("POL-006", "Packaging Tamper Evidence Audit", "HIGH", 16, 1),
    ("POL-007", "High-Value Damage Auto-Escalation", "CRITICAL", 4, 1),
    ("POL-008", "COD Refund Bank Detail Gate", "MEDIUM", 24, 1),
    ("POL-009", "Repeat Defect Merchant Penalty", "HIGH", 8, 1),
    ("POL-010", "Expired Coupon Adjustment Review", "LOW", 72, 0),
    ("POL-011", "Counterfeit Suspicion Quarantine", "CRITICAL", 6, 1),
    ("POL-012", "SLA Breach Supervisor Alert", "MEDIUM", 12, 1),
]

TICKET_MESSAGES = {
    "LATE_DELIVERY": [
        "Order has been stuck at the Mumbai hub for four days without scan updates.",
        "Expected delivery was yesterday evening, courier marked address incomplete.",
        "Package missed the promised two-day Bengaluru slot and still shows in transit.",
        "Tracking link has not refreshed since dispatch from the Pune warehouse.",
        "Festival order is delayed by five days; please expedite or cancel for refund.",
        "Delivery partner rescheduled twice without calling my registered number.",
    ],
    "DAMAGED_ITEM": [
        "Outer carton was crushed on arrival and the glass lid inside is cracked.",
        "Received speaker with a dented grille and rattling sound when powered on.",
        "Ceramic diffuser arrived broken despite fragile tape on the parcel.",
        "Product box looks wet from rain and the inner electronics will not turn on.",
        "Kettle handle snapped right out of the sealed box; requesting replacement.",
        "Serum bottle leaked inside the pouch and damaged the retail carton.",
    ],
    "MISSING_PART": [
        "USB-C charging cable was missing from the earbud retail box.",
        "Received the masala box without two inner spice cups.",
        "Package contained only one dumbbell rod instead of the complete pair.",
        "Instruction booklet and warranty card were missing from the appliance box.",
        "Extra ear tips and carry pouch promised on the listing are absent.",
    ],
    "WRONG_SIZE": [
        "Ordered size L kurta set but received size S with an L outer sticker.",
        "Sneakers delivered are UK 9 instead of the UK 7 selected at checkout.",
        "Chino trousers waist tag says 32 but fits closer to 36.",
        "Linen shirt sleeve length does not match the size chart on the app.",
    ],
    "REFUND_DELAY": [
        "Return pickup completed six days ago, but UPI refund is still pending.",
        "Cancelled order amount has not reflected in my credit card statement yet.",
        "Refund reference ID is invalid when I check with my bank branch.",
        "COD bank transfer refund failed twice even after updating IFSC details.",
        "Wallet cashback reversed, yet base order refund is missing.",
    ],
    "BILLING_ERROR": [
        "UPI debited twice for the same checkout session; please reverse one charge.",
        "GST invoice shows incorrect billing state and missing business GSTIN.",
        "Promo code discount applied on cart vanished in the final payment screen.",
        "Charged full MRP instead of the listed weekend flash-sale price.",
    ],
    "PACKAGING_ISSUE": [
        "Security seal tape appeared peeled and re-taped before delivery.",
        "Item arrived inside an oversized box with zero bubble wrap cushioning.",
        "Wrong gift message sleeve was slipped inside the birthday parcel.",
    ],
    "QUALITY_MISMATCH": [
        "Fabric color looks much darker than the product studio photos online.",
        "Battery backup barely lasts two hours instead of the advertised twelve.",
        "Stitching near the collar came loose after a single gentle wash.",
    ],
}

# Exact target counts for defect_tags (total = 6,000)
# Top 3 clearly > 800; bottom 5 clearly < 800 for a crisp HAVING COUNT(*) > 800 lab.
DEFECT_TARGETS = [
    ("LATE_DELIVERY", 1280),
    ("DAMAGED_ITEM", 1090),
    ("REFUND_DELAY", 910),
    ("MISSING_PART", 710),
    ("WRONG_SIZE", 610),
    ("BILLING_ERROR", 530),
    ("PACKAGING_ISSUE", 460),
    ("QUALITY_MISMATCH", 410),
]

TARGET_CUSTOMERS = 2000
TARGET_ORDERS = 6000
TARGET_ORDER_ITEMS = 9000
TARGET_TICKETS = 4500
TARGET_REVIEWS = 3500
TARGET_POL007 = 152  # squarely in 120–180 range


def weighted_choice(rng: random.Random, weighted_items: list[tuple[str, float]]) -> str:
    values = [item[0] for item in weighted_items]
    weights = [item[1] for item in weighted_items]
    return rng.choices(values, weights=weights, k=1)[0]


def fmt_dt(dt: datetime | None) -> str:
    return "" if dt is None else dt.strftime("%Y-%m-%d %H:%M:%S")


def fmt_date(dt: datetime | None) -> str:
    return "" if dt is None else dt.strftime("%Y-%m-%d")


def sql_literal(val: object) -> str:
    if val is None or val == "":
        return "NULL"
    if isinstance(val, (int, float)):
        return str(val)
    text = str(val).replace("\\", "\\\\").replace("'", "''")
    return f"'{text}'"


def check_no_banned_terms(text: str, context: str) -> None:
    if not BANNED_TERMS:
        return
    low = text.lower()
    for term in BANNED_TERMS:
        if term in low:
            raise ValueError(f"Banned term '{term}' found in {context}: {text[:120]}")


def generate_customers(rng: random.Random) -> list[dict]:
    customers = []
    used_emails: set[str] = set()
    used_phones: set[str] = set()
    base_date = datetime(2023, 1, 1)

    for i in range(1, TARGET_CUSTOMERS + 1):
        cid = f"CUST-{i:05d}"
        first = rng.choice(FIRST_NAMES)
        last = rng.choice(LAST_NAMES)
        full_name = f"{first} {last}"

        clean_first = "".join(ch for ch in first.lower() if ch.isalpha())
        clean_last = "".join(ch for ch in last.lower() if ch.isalpha())
        domain = rng.choice(EMAIL_DOMAINS)
        email = f"{clean_first}.{clean_last}.{i:04d}@{domain}"
        while email in used_emails:
            email = f"{clean_first}.{clean_last}.{rng.randint(1000, 99999)}@{domain}"
        used_emails.add(email)

        # Leave ~6% phone numbers NULL for realistic IS NULL practice
        if rng.random() < 0.06:
            phone = None
        else:
            prefix = rng.choice(["98", "97", "96", "99", "91", "90", "88", "87", "79", "70"])
            phone_num = f"+91-{prefix}{rng.randint(10000000, 99999999)}"
            while phone_num in used_phones:
                phone_num = f"+91-{prefix}{rng.randint(10000000, 99999999)}"
            used_phones.add(phone_num)
            phone = phone_num

        city = weighted_choice(rng, CITIES)
        signup_dt = base_date + timedelta(days=rng.randint(0, 950))
        tier = weighted_choice(rng, LOYALTY_TIERS)

        # Realistic dummy SHA-256 hex password hash (never plaintext credentials)
        salt = f"bazaarpulse-synth-{SEED}-{cid}"
        pwd_hash = hashlib.sha256(salt.encode("utf-8")).hexdigest()

        check_no_banned_terms(full_name + " " + email, f"customers[{cid}]")
        customers.append(
            {
                "customer_id": cid,
                "full_name": full_name,
                "email_id": email,
                "phone_number": phone,
                "city": city,
                "signup_date": fmt_date(signup_dt),
                "loyalty_tier": tier,
                "pwd_hash": pwd_hash,
                "_signup_dt": signup_dt,
            }
        )
    return customers


def generate_orders_and_items(
    rng: random.Random, customers: list[dict]
) -> tuple[list[dict], list[dict]]:
    # Decide number of items per order summing to exactly TARGET_ORDER_ITEMS (9,000)
    # Every order gets at least 1 item; extra 3,000 items distributed across orders.
    item_counts = [1] * TARGET_ORDERS
    extra = TARGET_ORDER_ITEMS - TARGET_ORDERS
    for _ in range(extra):
        idx = rng.randrange(TARGET_ORDERS)
        while item_counts[idx] >= 4:
            idx = rng.randrange(TARGET_ORDERS)
        item_counts[idx] += 1

    # Realistic order distribution: most customers have 1–6 orders, some stay at 0
    order_customer_indices: list[int] = []
    # Guarantee first 1,850 customers have at least 1 order; ~150 stay orderless for realism
    active_pool = list(range(TARGET_CUSTOMERS))
    rng.shuffle(active_pool)
    active_customers = active_pool[:1850]
    order_customer_indices.extend(active_customers)
    while len(order_customer_indices) < TARGET_ORDERS:
        order_customer_indices.append(rng.choice(active_customers))
    rng.shuffle(order_customer_indices)

    orders = []
    order_items = []
    item_seq = 1
    end_cutoff = datetime(2026, 11, 30)

    for i in range(1, TARGET_ORDERS + 1):
        oid = f"ORD-{i:06d}"
        cust = customers[order_customer_indices[i - 1]]
        earliest = max(cust["_signup_dt"], datetime(2024, 1, 1))
        span_days = max(1, (end_cutoff - earliest).days)
        order_dt = earliest + timedelta(days=rng.randint(0, span_days))

        status = weighted_choice(
            rng,
            [
                ("DELIVERED", 0.66),
                ("RETURNED", 0.11),
                ("SHIPPED", 0.09),
                ("CANCELLED", 0.08),
                ("PROCESSING", 0.06),
            ],
        )

        if status in ("DELIVERED", "RETURNED"):
            delivery_dt = order_dt + timedelta(days=rng.randint(2, 10))
            if delivery_dt > datetime(2026, 12, 10):
                delivery_dt = datetime(2026, 12, 10)
        else:
            delivery_dt = None

        payment_method = weighted_choice(rng, PAYMENT_METHODS)
        if status == "CANCELLED":
            payment_status = rng.choices(["REFUNDED", "FAILED", "PENDING"], weights=[0.55, 0.30, 0.15], k=1)[0]
        elif status == "RETURNED":
            payment_status = rng.choices(["REFUNDED", "PAID"], weights=[0.82, 0.18], k=1)[0]
        elif status == "PROCESSING":
            payment_status = rng.choices(["PAID", "PENDING"], weights=[0.70, 0.30], k=1)[0]
        elif payment_method == "COD" and status == "SHIPPED":
            payment_status = "PENDING"
        else:
            payment_status = "PAID"

        n_items = item_counts[i - 1]
        chosen_products = rng.sample(CATALOG, k=n_items)
        amount_total = 0.0
        for product_name, category, min_p, max_p in chosen_products:
            qty = rng.choices([1, 2, 3], weights=[0.74, 0.20, 0.06], k=1)[0]
            # Clean retail rupee prices ending in 9 or 0
            raw_price = rng.randint(min_p, max_p)
            unit_price = round(raw_price / 10) * 10 - 1
            if unit_price < min_p - 10:
                unit_price = min_p
            line_total = round(qty * float(unit_price), 2)
            amount_total += line_total

            order_items.append(
                {
                    "order_item_id": f"ITM-{item_seq:06d}",
                    "order_id": oid,
                    "product_name": product_name,
                    "category": category,
                    "quantity": qty,
                    "unit_price_inr": f"{unit_price:.2f}",
                }
            )
            item_seq += 1

        orders.append(
            {
                "order_id": oid,
                "customer_id": cust["customer_id"],
                "order_date": fmt_date(order_dt),
                "delivery_date": fmt_date(delivery_dt),
                "order_status": status,
                "payment_method": payment_method,
                "payment_status": payment_status,
                "order_amount_inr": f"{amount_total:.2f}",
                "_order_dt": order_dt,
            }
        )

    return orders, order_items


def generate_tickets_defects_reviews(
    rng: random.Random, orders: list[dict]
) -> tuple[list[dict], list[dict], list[dict]]:
    # Build order assignment for 4,500 tickets so multi-ticket orders are clearly present.
    # Guarantee 120 orders with 3 tickets, 450 orders with 2 tickets, rest with 1 ticket.
    # 120*3 + 450*2 + 3240*1 = 360 + 900 + 3240 = 4500 tickets across 3,810 distinct orders.
    order_indices = list(range(len(orders)))
    rng.shuffle(order_indices)

    ticket_order_indices: list[int] = []
    # Highlight one high-value delivered/returned order with 4 tickets (ideal ER diagram example)
    # Pick an order >= ₹4,000 if possible
    showcase_idx = next(
        idx for idx in order_indices if float(orders[idx]["order_amount_inr"]) >= 4000
        and orders[idx]["order_status"] in ("DELIVERED", "RETURNED")
    )
    remaining = [idx for idx in order_indices if idx != showcase_idx]

    ticket_order_indices.extend([showcase_idx] * 4)
    # 118 orders * 3 tickets = 354
    triple_orders = remaining[:118]
    for idx in triple_orders:
        ticket_order_indices.extend([idx] * 3)
    # 450 orders * 2 tickets = 900
    double_orders = remaining[118 : 118 + 450]
    for idx in double_orders:
        ticket_order_indices.extend([idx] * 2)
    # Remaining single tickets = 4500 - 4 - 354 - 900 = 3242
    single_needed = TARGET_TICKETS - len(ticket_order_indices)
    single_orders = remaining[118 + 450 : 118 + 450 + single_needed]
    ticket_order_indices.extend(single_orders)
    assert len(ticket_order_indices) == TARGET_TICKETS

    # Pre-build exact defect category pool (6,000 items)
    defect_pool: list[str] = []
    for cat, cnt in DEFECT_TARGETS:
        defect_pool.extend([cat] * cnt)
    rng.shuffle(defect_pool)
    assert len(defect_pool) == sum(cnt for _, cnt in DEFECT_TARGETS)

    # First assign 1 primary defect to each of the 4,500 tickets
    # Use showcase order's 4 tickets for a realistic story: DAMAGED_ITEM, MISSING_PART, REFUND_DELAY, BILLING_ERROR
    primary_defects = defect_pool[:TARGET_TICKETS]
    extra_defects = defect_pool[TARGET_TICKETS:]

    # Mix non-showcase ticket assignments while keeping showcase order deterministic and compelling
    non_showcase_order_slots = [idx for idx in ticket_order_indices if idx != showcase_idx]
    rng.shuffle(non_showcase_order_slots)
    # Place showcase order's 4 tickets spread gently so ticket IDs feel organic
    all_slots: list[tuple[int, str | None]] = [(showcase_idx, c) for c in (
        "DAMAGED_ITEM", "MISSING_PART", "REFUND_DELAY", "BILLING_ERROR"
    )]
    showcase_cats = {"DAMAGED_ITEM", "MISSING_PART", "REFUND_DELAY", "BILLING_ERROR"}
    # Swap those 4 out of primary_defects so exact global counts remain unchanged
    temp_primary = list(primary_defects)
    for target_cat in showcase_cats:
        pos = temp_primary.index(target_cat)
        temp_primary.pop(pos)
    for idx, pcat in zip(non_showcase_order_slots, temp_primary):
        all_slots.append((idx, pcat))
    rng.shuffle(all_slots)

    # Sort ticket timestamps chronologically in the second half so recent OPEN tickets are vivid
    tickets: list[dict] = []
    ticket_meta: list[tuple[str, datetime, str]] = []  # (ticket_id, created_at, primary_defect)

    # Reserve distinct timestamps for recent OPEN tickets to ensure crisp Lab 1 ORDER BY
    recent_open_slots = set(rng.sample(range(TARGET_TICKETS), 24))
    recent_base = datetime(2026, 12, 20, 18, 45, 0)
    recent_open_list = sorted(recent_open_slots)
    recent_time_map = {
        slot_pos: recent_base - timedelta(minutes=idx * 47 + rng.randint(5, 30))
        for idx, slot_pos in enumerate(recent_open_list)
    }

    for i in range(TARGET_TICKETS):
        tid = f"TKT-{i + 1:06d}"
        o_idx, primary_cat = all_slots[i]
        ord_row = orders[o_idx]

        channel = weighted_choice(
            rng,
            [
                ("APP_CHAT", 0.38),
                ("WHATSAPP", 0.27),
                ("EMAIL", 0.21),
                ("PHONE", 0.14),
            ],
        )

        if i in recent_open_slots:
            status = "OPEN"
            created_dt = recent_time_map[i]
            resolved_dt = None
            priority = rng.choices(["HIGH", "URGENT", "MEDIUM"], weights=[0.42, 0.28, 0.30], k=1)[0]
        else:
            status = weighted_choice(
                rng,
                [
                    ("RESOLVED", 0.44),
                    ("CLOSED", 0.29),
                    ("IN_PROGRESS", 0.11),
                    ("ESCALATED", 0.09),
                    ("OPEN", 0.07),
                ],
            )
            order_dt = ord_row["_order_dt"]
            created_dt = order_dt + timedelta(days=rng.randint(1, 20), hours=rng.randint(8, 21), minutes=rng.randint(0, 59))
            if created_dt > datetime(2026, 12, 18, 23, 0, 0):
                created_dt = datetime(2026, 12, 18, rng.randint(9, 21), rng.randint(0, 59), 0)

            if primary_cat in ("DAMAGED_ITEM", "BILLING_ERROR"):
                priority = rng.choices(["HIGH", "URGENT", "MEDIUM", "LOW"], weights=[0.40, 0.22, 0.30, 0.08], k=1)[0]
            else:
                priority = rng.choices(["MEDIUM", "LOW", "HIGH", "URGENT"], weights=[0.42, 0.26, 0.24, 0.08], k=1)[0]

            if status in ("OPEN", "IN_PROGRESS"):
                resolved_dt = None
            elif status == "ESCALATED":
                resolved_dt = None if rng.random() < 0.72 else created_dt + timedelta(hours=rng.randint(18, 96))
            else:
                resolved_dt = created_dt + timedelta(hours=rng.randint(2, 120), minutes=rng.randint(0, 59))

        candidates = list(TICKET_MESSAGES[primary_cat])
        pm = ord_row["payment_method"]
        if primary_cat == "BILLING_ERROR" and pm != "UPI":
            candidates = [m for m in candidates if "UPI" not in m]
        elif primary_cat == "REFUND_DELAY":
            filtered = []
            for m in candidates:
                if "UPI" in m and pm != "UPI":
                    continue
                if "COD" in m and pm != "COD":
                    continue
                if "credit card" in m.lower() and pm != "CREDIT_CARD":
                    continue
                if "Wallet" in m and pm != "WALLET":
                    continue
                filtered.append(m)
            if filtered:
                candidates = filtered
            else:
                candidates = ["Refund reference ID is invalid when I check with my bank branch."]
        msg = rng.choice(candidates)
        check_no_banned_terms(msg, f"helpdesk_tickets[{tid}]")

        tickets.append(
            {
                "ticket_id": tid,
                "order_id": ord_row["order_id"],
                "customer_id": ord_row["customer_id"],
                "channel": channel,
                "ticket_status": status,
                "priority": priority,
                "customer_message": msg,
                "created_at": fmt_dt(created_dt),
                "resolved_at": fmt_dt(resolved_dt),
            }
        )
        ticket_meta.append((tid, created_dt, primary_cat))

    # Build defect_tags: 1 primary per ticket + 1,500 secondary tags on distinct tickets
    defect_tags: list[dict] = []
    tag_seq = 1
    detectors = [("CUSTOMER", 0.56), ("QA_BOT", 0.28), ("WAREHOUSE_SCAN", 0.16)]
    for tid, created_dt, primary_cat in ticket_meta:
        logged_dt = created_dt + timedelta(minutes=rng.randint(1, 25))
        defect_tags.append(
            {
                "tag_id": f"TAG-{tag_seq:06d}",
                "ticket_id": tid,
                "defect_category": primary_cat,
                "detected_by": weighted_choice(rng, detectors),
                "logged_at": fmt_dt(logged_dt),
            }
        )
        tag_seq += 1

    # Secondary tags (1,500) assigned to tickets without duplicating same primary category
    secondary_ticket_indices = rng.sample(range(TARGET_TICKETS), len(extra_defects))
    for t_idx, extra_cat in zip(secondary_ticket_indices, extra_defects):
        tid, created_dt, _ = ticket_meta[t_idx]
        logged_dt = created_dt + timedelta(minutes=rng.randint(30, 360))
        defect_tags.append(
            {
                "tag_id": f"TAG-{tag_seq:06d}",
                "ticket_id": tid,
                "defect_category": extra_cat,
                "detected_by": weighted_choice(rng, [("QA_BOT", 0.45), ("WAREHOUSE_SCAN", 0.30), ("CUSTOMER", 0.25)]),
                "logged_at": fmt_dt(logged_dt),
            }
        )
        tag_seq += 1

    # Build ticket_qa_reviews: 3,500 review events across ~2,750 distinct tickets
    # so COUNT(*) > COUNT(DISTINCT ticket_id) clearly holds for every reviewer_role!
    review_ticket_indices = rng.sample(range(TARGET_TICKETS), 2750)
    # Add 750 repeat review events so ~650–750 tickets have 2+ reviews
    for _ in range(TARGET_REVIEWS - len(review_ticket_indices)):
        review_ticket_indices.append(rng.choice(review_ticket_indices[:1000]))
    rng.shuffle(review_ticket_indices)
    assert len(review_ticket_indices) == TARGET_REVIEWS

    # Pick exact POL-007 slots (152) preferring DAMAGED_ITEM / high-value / ESCALATED tickets
    high_signal_positions = [
        pos for pos, t_idx in enumerate(review_ticket_indices)
        if ticket_meta[t_idx][2] in ("DAMAGED_ITEM", "PACKAGING_ISSUE", "BILLING_ERROR")
        or tickets[t_idx]["priority"] in ("HIGH", "URGENT")
    ]
    pol007_positions = set(rng.sample(high_signal_positions, TARGET_POL007))

    other_rules = [r[0] for r in POLICY_RULES if r[0] != "POL-007"]
    reviewer_roles = [
        ("L1_AGENT", 0.46),
        ("L2_SPECIALIST", 0.27),
        ("QA_AUDITOR", 0.16),
        ("TEAM_LEAD", 0.11),
    ]
    role_handling = {
        "L1_AGENT": (4, 18),
        "L2_SPECIALIST": (10, 38),
        "QA_AUDITOR": (8, 28),
        "TEAM_LEAD": (6, 26),
    }

    reviews: list[dict] = []
    seen_per_ticket: dict[int, int] = {}

    for i, t_idx in enumerate(review_ticket_indices, start=1):
        tid, created_dt, primary_cat = ticket_meta[t_idx]
        review_num = seen_per_ticket.get(t_idx, 0)
        seen_per_ticket[t_idx] = review_num + 1

        if (i - 1) in pol007_positions:
            triggered_rule = "POL-007"
            role = rng.choices(["L2_SPECIALIST", "TEAM_LEAD", "QA_AUDITOR"], weights=[0.45, 0.35, 0.20], k=1)[0]
            decision = rng.choices(["ESCALATED", "APPROVED", "NEEDS_INFO"], weights=[0.62, 0.26, 0.12], k=1)[0]
        else:
            # ~34% reviews have NULL triggered_rule_id (normal manual review without rule fire)
            if rng.random() < 0.34:
                triggered_rule = None
            else:
                triggered_rule = rng.choice(other_rules)
            role = weighted_choice(rng, reviewer_roles)
            decision = weighted_choice(
                rng,
                [
                    ("APPROVED", 0.46),
                    ("NEEDS_INFO", 0.22),
                    ("ESCALATED", 0.19),
                    ("REJECTED", 0.13),
                ],
            )

        lo, hi = role_handling[role]
        handling_min = round(rng.uniform(lo, hi), 1)
        reviewed_dt = created_dt + timedelta(hours=rng.randint(1, 24) + review_num * rng.randint(6, 30), minutes=rng.randint(0, 59))

        reviews.append(
            {
                "review_id": f"REV-{i:06d}",
                "ticket_id": tid,
                "reviewer_role": role,
                "triggered_rule_id": triggered_rule,
                "decision": decision,
                "handling_minutes": f"{handling_min:.1f}",
                "reviewed_at": fmt_dt(reviewed_dt),
            }
        )

    return tickets, defect_tags, reviews


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            cleaned = {k: ("" if row.get(k) is None else row[k]) for k in fieldnames}
            writer.writerow(cleaned)


def build_schema_sql() -> str:
    return """-- =====================================================================
-- BazaarPulse Support Lab - MySQL 8 Relational Schema
-- Repo: https://github.com/AzDevops143/-bazaarpulse-sql-lab
-- 100% synthetic Indian D2C marketplace & customer-support dataset
-- =====================================================================

DROP DATABASE IF EXISTS bazaarpulse_lab;
CREATE DATABASE bazaarpulse_lab
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE bazaarpulse_lab;

-- 1. Customers (~2,000 rows)
CREATE TABLE customers (
    customer_id    VARCHAR(12)  NOT NULL,
    full_name      VARCHAR(100) NOT NULL,
    email_id       VARCHAR(160) NOT NULL,
    phone_number   VARCHAR(20)  NULL,
    city           VARCHAR(40)  NOT NULL,
    signup_date    DATE         NOT NULL,
    loyalty_tier   ENUM('Standard', 'Silver', 'Gold', 'Platinum') NOT NULL DEFAULT 'Standard',
    pwd_hash       CHAR(64)     NOT NULL COMMENT 'Synthetic SHA-256 hex digest; never plaintext',
    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_email UNIQUE (email_id),
    CONSTRAINT uq_customers_phone UNIQUE (phone_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Shop Orders (~6,000 rows)
CREATE TABLE shop_orders (
    order_id          VARCHAR(12)   NOT NULL,
    customer_id       VARCHAR(12)   NOT NULL,
    order_date        DATE          NOT NULL,
    delivery_date     DATE          NULL,
    order_status      ENUM('DELIVERED', 'SHIPPED', 'PROCESSING', 'CANCELLED', 'RETURNED') NOT NULL,
    payment_method    ENUM('UPI', 'COD', 'CREDIT_CARD', 'DEBIT_CARD', 'NETBANKING', 'WALLET') NOT NULL,
    payment_status    ENUM('PAID', 'PENDING', 'FAILED', 'REFUNDED') NOT NULL,
    order_amount_inr  DECIMAL(10,2) NOT NULL,
    CONSTRAINT pk_shop_orders PRIMARY KEY (order_id),
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_order_amount_nonneg CHECK (order_amount_inr >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Order Items (~9,000 rows)
CREATE TABLE order_items (
    order_item_id   VARCHAR(12)   NOT NULL,
    order_id        VARCHAR(12)   NOT NULL,
    product_name    VARCHAR(100)  NOT NULL,
    category        ENUM('Electronics', 'Apparel', 'Home & Kitchen', 'Beauty', 'Books', 'Fitness') NOT NULL,
    quantity        SMALLINT      NOT NULL,
    unit_price_inr  DECIMAL(10,2) NOT NULL,
    CONSTRAINT pk_order_items PRIMARY KEY (order_item_id),
    CONSTRAINT fk_items_order FOREIGN KEY (order_id)
        REFERENCES shop_orders (order_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT chk_item_qty_pos CHECK (quantity > 0),
    CONSTRAINT chk_item_price_pos CHECK (unit_price_inr > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Policy Rules (12 rows)
CREATE TABLE policy_rules (
    rule_id      VARCHAR(10)  NOT NULL,
    rule_name    VARCHAR(100) NOT NULL,
    severity     ENUM('LOW', 'MEDIUM', 'HIGH', 'CRITICAL') NOT NULL,
    sla_hours    SMALLINT     NOT NULL,
    active_flag  TINYINT(1)   NOT NULL DEFAULT 1,
    CONSTRAINT pk_policy_rules PRIMARY KEY (rule_id),
    CONSTRAINT chk_sla_pos CHECK (sla_hours > 0),
    CONSTRAINT chk_active_bool CHECK (active_flag IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Helpdesk Tickets (~4,500 rows)
CREATE TABLE helpdesk_tickets (
    ticket_id         VARCHAR(12)  NOT NULL,
    order_id          VARCHAR(12)  NOT NULL,
    customer_id       VARCHAR(12)  NOT NULL,
    channel           ENUM('APP_CHAT', 'EMAIL', 'PHONE', 'WHATSAPP') NOT NULL,
    ticket_status     ENUM('OPEN', 'IN_PROGRESS', 'ESCALATED', 'RESOLVED', 'CLOSED') NOT NULL,
    priority          ENUM('LOW', 'MEDIUM', 'HIGH', 'URGENT') NOT NULL,
    customer_message  VARCHAR(300) NOT NULL,
    created_at        DATETIME     NOT NULL,
    resolved_at       DATETIME     NULL,
    CONSTRAINT pk_helpdesk_tickets PRIMARY KEY (ticket_id),
    CONSTRAINT fk_tickets_order FOREIGN KEY (order_id)
        REFERENCES shop_orders (order_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_tickets_customer FOREIGN KEY (customer_id)
        REFERENCES customers (customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Defect Tags (~6,000 rows)
CREATE TABLE defect_tags (
    tag_id           VARCHAR(12) NOT NULL,
    ticket_id        VARCHAR(12) NOT NULL,
    defect_category  ENUM(
        'LATE_DELIVERY', 'DAMAGED_ITEM', 'MISSING_PART', 'WRONG_SIZE',
        'REFUND_DELAY', 'BILLING_ERROR', 'PACKAGING_ISSUE', 'QUALITY_MISMATCH'
    ) NOT NULL,
    detected_by      ENUM('CUSTOMER', 'QA_BOT', 'WAREHOUSE_SCAN') NOT NULL,
    logged_at        DATETIME    NOT NULL,
    CONSTRAINT pk_defect_tags PRIMARY KEY (tag_id),
    CONSTRAINT fk_tags_ticket FOREIGN KEY (ticket_id)
        REFERENCES helpdesk_tickets (ticket_id)
        ON UPDATE CASCADE ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Ticket QA Reviews (~3,500 rows)
CREATE TABLE ticket_qa_reviews (
    review_id          VARCHAR(12)  NOT NULL,
    ticket_id          VARCHAR(12)  NOT NULL,
    reviewer_role      ENUM('L1_AGENT', 'L2_SPECIALIST', 'TEAM_LEAD', 'QA_AUDITOR') NOT NULL,
    triggered_rule_id  VARCHAR(10)  NULL,
    decision           ENUM('APPROVED', 'ESCALATED', 'NEEDS_INFO', 'REJECTED') NOT NULL,
    handling_minutes   DECIMAL(5,1) NOT NULL,
    reviewed_at        DATETIME     NOT NULL,
    CONSTRAINT pk_ticket_qa_reviews PRIMARY KEY (review_id),
    CONSTRAINT fk_reviews_ticket FOREIGN KEY (ticket_id)
        REFERENCES helpdesk_tickets (ticket_id)
        ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_reviews_rule FOREIGN KEY (triggered_rule_id)
        REFERENCES policy_rules (rule_id)
        ON UPDATE CASCADE ON DELETE SET NULL,
    CONSTRAINT chk_handling_nonneg CHECK (handling_minutes >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Helpful secondary indexes for analytical queries
CREATE INDEX idx_orders_customer        ON shop_orders (customer_id);
CREATE INDEX idx_orders_payment_method  ON shop_orders (payment_method);
CREATE INDEX idx_orders_status          ON shop_orders (order_status);
CREATE INDEX idx_items_order            ON order_items (order_id);
CREATE INDEX idx_tickets_order          ON helpdesk_tickets (order_id);
CREATE INDEX idx_tickets_status_created ON helpdesk_tickets (ticket_status, created_at DESC);
CREATE INDEX idx_tags_category          ON defect_tags (defect_category);
CREATE INDEX idx_tags_ticket            ON defect_tags (ticket_id);
CREATE INDEX idx_reviews_rule_reviewed  ON ticket_qa_reviews (triggered_rule_id, reviewed_at DESC);
CREATE INDEX idx_reviews_role           ON ticket_qa_reviews (reviewer_role);
"""


def write_batched_inserts(
    out_file,
    table_name: str,
    columns: list[str],
    rows: list[dict],
    numeric_cols: set[str],
) -> None:
    out_file.write(f"-- Table: {table_name} ({len(rows):,} rows)\n")
    col_list = ", ".join(columns)
    for start in range(0, len(rows), BATCH_SIZE):
        chunk = rows[start : start + BATCH_SIZE]
        out_file.write(f"INSERT INTO {table_name} ({col_list}) VALUES\n")
        lines = []
        for row in chunk:
            vals = []
            for col in columns:
                v = row.get(col)
                if v is None or v == "":
                    vals.append("NULL")
                elif col in numeric_cols:
                    vals.append(str(v))
                else:
                    vals.append(sql_literal(v))
            lines.append("  (" + ", ".join(vals) + ")")
        out_file.write(",\n".join(lines) + ";\n")
    out_file.write("\n")


def build_load_csv_sql() -> str:
    return """-- =====================================================================
-- BazaarPulse Support Lab - Fast CSV Import (MySQL 8 Alternative)
-- Run after sql/01_schema.sql. Replace <PATH_TO_REPO> with your folder.
--
-- Important MySQL 8 / Windows Notes:
--   1. Always use forward slashes (/) in <PATH_TO_REPO> on Windows, e.g.:
--        D:/NLP/bazaarpulse-sql-lab/data/customers.csv
--   2. All 7 CSVs use CRLF (\\r\\n) line endings, so LINES TERMINATED BY '\\r\\n'
--      is required to avoid trailing '\\r' corrupting the last column.
--   3. Error 3948 (server disabled local_infile):
--        SET GLOBAL local_infile = 1;
--   4. Error 2068 (client disabled local_infile in MySQL Workbench):
--        Edit Connection -> Advanced -> Others: add OPT_LOCAL_INFILE=1
--      (or connect via CLI: mysql --local-infile=1 -u root -p)
-- =====================================================================

USE bazaarpulse_lab;

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/customers.csv'
INTO TABLE customers
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\\r\\n'
IGNORE 1 LINES
(customer_id, full_name, email_id, @phone_number, city, signup_date, loyalty_tier, pwd_hash)
SET phone_number = NULLIF(@phone_number, '');

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/shop_orders.csv'
INTO TABLE shop_orders
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\\r\\n'
IGNORE 1 LINES
(order_id, customer_id, order_date, @delivery_date, order_status, payment_method, payment_status, order_amount_inr)
SET delivery_date = NULLIF(@delivery_date, '');

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/order_items.csv'
INTO TABLE order_items
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\\r\\n'
IGNORE 1 LINES
(order_item_id, order_id, product_name, category, quantity, unit_price_inr);

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/policy_rules.csv'
INTO TABLE policy_rules
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\\r\\n'
IGNORE 1 LINES
(rule_id, rule_name, severity, sla_hours, active_flag);

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/helpdesk_tickets.csv'
INTO TABLE helpdesk_tickets
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\\r\\n'
IGNORE 1 LINES
(ticket_id, order_id, customer_id, channel, ticket_status, priority, customer_message, created_at, @resolved_at)
SET resolved_at = NULLIF(@resolved_at, '');

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/defect_tags.csv'
INTO TABLE defect_tags
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\\r\\n'
IGNORE 1 LINES
(tag_id, ticket_id, defect_category, detected_by, logged_at);

LOAD DATA LOCAL INFILE '<PATH_TO_REPO>/data/ticket_qa_reviews.csv'
INTO TABLE ticket_qa_reviews
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\\r\\n'
IGNORE 1 LINES
(review_id, ticket_id, reviewer_role, @triggered_rule_id, decision, handling_minutes, reviewed_at)
SET triggered_rule_id = NULLIF(@triggered_rule_id, '');
"""


def main() -> None:
    rng = random.Random(SEED)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SQL_DIR.mkdir(parents=True, exist_ok=True)

    customers = generate_customers(rng)
    orders, order_items = generate_orders_and_items(rng, customers)
    policy_rules = [
        {
            "rule_id": r[0],
            "rule_name": r[1],
            "severity": r[2],
            "sla_hours": r[3],
            "active_flag": r[4],
        }
        for r in POLICY_RULES
    ]
    tickets, defect_tags, reviews = generate_tickets_defects_reviews(rng, orders)

    tables = [
        (
            "customers",
            ["customer_id", "full_name", "email_id", "phone_number", "city", "signup_date", "loyalty_tier", "pwd_hash"],
            customers,
            set(),
        ),
        (
            "shop_orders",
            ["order_id", "customer_id", "order_date", "delivery_date", "order_status", "payment_method", "payment_status", "order_amount_inr"],
            orders,
            {"order_amount_inr"},
        ),
        (
            "order_items",
            ["order_item_id", "order_id", "product_name", "category", "quantity", "unit_price_inr"],
            order_items,
            {"quantity", "unit_price_inr"},
        ),
        (
            "policy_rules",
            ["rule_id", "rule_name", "severity", "sla_hours", "active_flag"],
            policy_rules,
            {"sla_hours", "active_flag"},
        ),
        (
            "helpdesk_tickets",
            ["ticket_id", "order_id", "customer_id", "channel", "ticket_status", "priority", "customer_message", "created_at", "resolved_at"],
            tickets,
            set(),
        ),
        (
            "defect_tags",
            ["tag_id", "ticket_id", "defect_category", "detected_by", "logged_at"],
            defect_tags,
            set(),
        ),
        (
            "ticket_qa_reviews",
            ["review_id", "ticket_id", "reviewer_role", "triggered_rule_id", "decision", "handling_minutes", "reviewed_at"],
            reviews,
            {"handling_minutes"},
        ),
    ]

    for name, cols, rows, _ in tables:
        write_csv(DATA_DIR / f"{name}.csv", cols, rows)

    schema_sql = build_schema_sql()
    check_no_banned_terms(schema_sql, "sql/01_schema.sql")
    (SQL_DIR / "01_schema.sql").write_text(schema_sql, encoding="utf-8")

    load_csv_sql = build_load_csv_sql()
    check_no_banned_terms(load_csv_sql, "sql/02_load_csv_mysql.sql")
    (SQL_DIR / "02_load_csv_mysql.sql").write_text(load_csv_sql, encoding="utf-8")

    seed_path = SQL_DIR / "02_seed_data.sql"
    with seed_path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(
            "-- =====================================================================\n"
            "-- BazaarPulse Support Lab - Batched Seed Data (MySQL 8)\n"
            f"-- Deterministic seed: {SEED} | Batch size: {BATCH_SIZE} rows/INSERT\n"
            "-- Run after sql/01_schema.sql\n"
            "-- =====================================================================\n\n"
            "USE bazaarpulse_lab;\n\n"
            "SET autocommit = 0;\n\n"
        )
        for name, cols, rows, num_cols in tables:
            write_batched_inserts(f, name, cols, rows, num_cols)
        f.write("COMMIT;\nSET autocommit = 1;\n")

    total = sum(len(rows) for _, _, rows, _ in tables)
    print(f"Generated BazaarPulse Support Lab ({total:,} total rows across {len(tables)} tables):")
    for name, _, rows, _ in tables:
        print(f"  - {name:20s}: {len(rows):>6,d} rows")


if __name__ == "__main__":
    main()
