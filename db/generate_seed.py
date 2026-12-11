"""Deterministic PostgreSQL seed data generator for the e-commerce database.

Generates `db/seed.sql` with 7 calendar months of sales data (June–December 2026),
24 products across 6 categories and 4 price tiers, historical price changes,
promotions, inventory, payments, and product reviews.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

SEED = 20261209
START_DATE = date(2026, 6, 1)
END_DATE = date(2026, 12, 8)  # > 6 full months (191 days across 7 calendar months)
OUTPUT_PATH = Path(__file__).resolve().parent / "seed.sql"


def money(value: Decimal | float | int | str) -> Decimal:
    """Quantize a numeric value to 2 decimal places using standard rounding."""
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def sql_str(value: str | None) -> str:
    """Escape a Python string as a single-quoted SQL literal."""
    if value is None:
        return "NULL"
    return "'" + value.replace("'", "''") + "'"


@dataclass(frozen=True)
class ProductDef:
    product_id: int
    sku: str
    name: str
    category_id: int
    brand: str
    unit_cost: Decimal
    base_price: Decimal
    price_tier: str
    weight_kg: Decimal
    popularity_weight: float


@dataclass(frozen=True)
class PromoDef:
    promotion_id: int
    promo_code: str
    campaign_name: str
    discount_pct: Decimal
    starts_at: date
    ends_at: date


CATEGORIES = [
    (1, "Electronics", "electronics", "Audio, computing peripherals, smart devices, and personal electronics."),
    (2, "Home & Kitchen", "home-kitchen", "Smart home appliances, cookware, coffee gear, and home essentials."),
    (3, "Apparel", "apparel", "Everyday wear, performance outerwear, and footwear."),
    (4, "Fitness & Outdoors", "fitness-outdoors", "Home gym equipment, recovery gear, and outdoor accessories."),
    (5, "Office & Workspace", "office-workspace", "Ergonomic chairs, standing desks, lighting, and desk accessories."),
    (6, "Beauty & Personal Care", "beauty-personal-care", "Skincare devices, grooming kits, and daily essentials."),
]

PRODUCTS = [
    # Electronics (1)
    ProductDef(1, "ELC-EAR-001", "AeroBuds Wireless Earbuds", 1, "SoundCoreX", money("28.00"), money("79.99"), "mid_range", Decimal("0.18"), 3.4),
    ProductDef(2, "ELC-CHG-002", "VoltMax 65W GaN USB-C Charger", 1, "VoltMax", money("11.50"), money("34.99"), "budget", Decimal("0.22"), 4.1),
    ProductDef(3, "ELC-MON-003", "UltraView 27-inch 4K IPS Monitor", 1, "UltraView", money("215.00"), money("449.00"), "premium", Decimal("6.40"), 1.5),
    ProductDef(4, "ELC-LAP-004", "ProBook 14 Workstation Laptop", 1, "NexTech", money("760.00"), money("1299.00"), "luxury", Decimal("1.45"), 0.8),
    # Home & Kitchen (2)
    ProductDef(5, "HOM-COF-005", "BaristaPro Espresso Machine", 2, "BrewCraft", money("165.00"), money("389.00"), "premium", Decimal("7.80"), 1.6),
    ProductDef(6, "HOM-AIR-006", "CrispChef 6L Digital Air Fryer", 2, "CrispChef", money("48.00"), money("119.99"), "mid_range", Decimal("4.90"), 2.9),
    ProductDef(7, "HOM-MUG-007", "ThermoLock Insulated Tumbler 20oz", 2, "HydroPeak", money("6.50"), money("24.99"), "budget", Decimal("0.35"), 4.6),
    ProductDef(8, "HOM-PUR-008", "PureAir HEPA-13 Smart Purifier", 2, "PureAir", money("92.00"), money("229.00"), "premium", Decimal("5.20"), 1.8),
    # Apparel (3)
    ProductDef(9, "APP-JKT-009", "AlpineShield Waterproof Shell Jacket", 3, "NorthTrail", money("54.00"), money("149.00"), "mid_range", Decimal("0.65"), 2.3),
    ProductDef(10, "APP-TEE-010", "MerinoLite Crewneck Tee", 3, "LoomWorks", money("12.00"), money("38.00"), "budget", Decimal("0.22"), 4.0),
    ProductDef(11, "APP-SHO-011", "StrideFlow Carbon Running Shoes", 3, "StrideFlow", money("68.00"), money("189.00"), "mid_range", Decimal("0.78"), 2.4),
    ProductDef(12, "APP-CAS-012", "Heritage Cashmere Overcoat", 3, "AtelierNine", money("310.00"), money("749.00"), "luxury", Decimal("1.60"), 0.6),
    # Fitness & Outdoors (4)
    ProductDef(13, "FIT-MAT-013", "GripPro Non-Slip Yoga Mat 6mm", 4, "ZenFlex", money("10.50"), money("32.99"), "budget", Decimal("1.10"), 3.8),
    ProductDef(14, "FIT-KTB-014", "IronCore Adjustable Dumbbell Set", 4, "IronCore", money("135.00"), money("319.00"), "premium", Decimal("24.00"), 1.4),
    ProductDef(15, "FIT-WAT-015", "PulseTrack GPS Multisport Watch", 4, "PulseTrack", money("112.00"), money("269.00"), "premium", Decimal("0.12"), 2.0),
    ProductDef(16, "FIT-BTL-016", "TrailPack 30L Hydration Daypack", 4, "NorthTrail", money("34.00"), money("94.50"), "mid_range", Decimal("0.95"), 2.5),
    # Office & Workspace (5)
    ProductDef(17, "OFF-CHR-017", "ErgoMesh Executive Task Chair", 5, "ErgoForm", money("240.00"), money("549.00"), "luxury", Decimal("18.50"), 1.0),
    ProductDef(18, "OFF-DSK-018", "LiftPro Dual-Motor Standing Desk", 5, "ErgoForm", money("295.00"), money("699.00"), "luxury", Decimal("34.00"), 0.9),
    ProductDef(19, "OFF-KBD-019", "TactileKey 75% Mechanical Keyboard", 5, "KeyCraft", money("44.00"), money("129.00"), "mid_range", Decimal("0.92"), 3.0),
    ProductDef(20, "OFF-LMP-020", "LumiBar Monitor Light Bar", 5, "LumiDesk", money("14.00"), money("44.99"), "budget", Decimal("0.48"), 3.5),
    # Beauty & Personal Care (6)
    ProductDef(21, "BTY-SER-021", "HydraGlow Vitamin C Serum 30ml", 6, "BotaniLab", money("7.20"), money("29.00"), "budget", Decimal("0.15"), 4.2),
    ProductDef(22, "BTY-DRY-022", "IonicSilk High-Speed Hair Dryer", 6, "AuraStyle", money("78.00"), money("219.00"), "premium", Decimal("0.72"), 1.7),
    ProductDef(23, "BTY-TRM-023", "PrecisionPro Titanium Grooming Kit", 6, "VeloCare", money("26.00"), money("74.99"), "mid_range", Decimal("0.45"), 2.8),
    ProductDef(24, "BTY-LED-024", "DermaWave LED Facial Therapy Mask", 6, "BotaniLab", money("145.00"), money("399.00"), "premium", Decimal("0.68"), 1.1),
]

WAREHOUSES = [
    (1, "US-EAST", "Newark Fulfillment Hub", "East Coast", "USA"),
    (2, "US-WEST", "Reno Logistics Center", "West Coast", "USA"),
    (3, "EU-CENT", "Frankfurt Distribution Hub", "Central Europe", "Germany"),
    (4, "APAC-SO", "Singapore Regional Depot", "Southeast Asia", "Singapore"),
]

PROMOTIONS = [
    PromoDef(1, "SUMMER15", "Summer Kickoff Sale", Decimal("15.00"), date(2026, 6, 12), date(2026, 6, 28)),
    PromoDef(2, "BACK2SCHOOL", "Back to School & Campus Tech", Decimal("12.00"), date(2026, 8, 10), date(2026, 9, 6)),
    PromoDef(3, "AUTUMN10", "Autumn Refresh Event", Decimal("10.00"), date(2026, 10, 5), date(2026, 10, 18)),
    PromoDef(4, "BLACKFRIDAY25", "Black Friday & Cyber Week", Decimal("25.00"), date(2026, 11, 20), date(2026, 12, 1)),
    PromoDef(5, "HOLIDAY12", "Early Holiday Gifting", Decimal("12.00"), date(2026, 12, 2), date(2026, 12, 24)),
]

FIRST_NAMES = [
    "Aarav", "Maya", "Liam", "Sophia", "Noah", "Olivia", "Ethan", "Zara",
    "Lucas", "Aria", "Mason", "Elena", "Caleb", "Nadia", "Julian", "Priya",
    "Owen", "Hannah", "Leo", "Chloe", "Victor", "Ananya", "Isaac", "Clara",
    "Daniel", "Sienna", "Mateo", "Nora", "Rohan", "Evelyn",
]

LAST_NAMES = [
    "Patel", "Chen", "Miller", "Garcia", "Kim", "Nguyen", "Johnson", "Singh",
    "Martinez", "Brown", "Walker", "Sharma", "Lopez", "Wilson", "Taylor", "Anderson",
    "Thomas", "Moore", "Jackson", "Lee", "Harris", "Clark", "Lewis", "Robinson",
]

CITIES = [
    ("Austin", "TX", "USA"),
    ("Seattle", "WA", "USA"),
    ("New York", "NY", "USA"),
    ("Chicago", "IL", "USA"),
    ("San Francisco", "CA", "USA"),
    ("Boston", "MA", "USA"),
    ("Denver", "CO", "USA"),
    ("Atlanta", "GA", "USA"),
    ("Toronto", "ON", "Canada"),
    ("London", "Greater London", "UK"),
    ("Berlin", "Berlin", "Germany"),
    ("Singapore", "Central", "Singapore"),
]

REVIEW_TITLES = {
    5: ["Exceeded expectations", "Worth every penny", "Fantastic build quality", "Use it every single day"],
    4: ["Very solid purchase", "Great value for the price", "Works reliably", "Happy with performance"],
    3: ["Decent overall", "Meets basic expectations", "Good but slightly pricey"],
    2: ["Expected better finish", "Mixed experience so far"],
    1: ["Not what I expected", "Had an issue out of the box"],
}


def build_price_history() -> list[tuple[int, Decimal, date, date | None, str]]:
    """Create realistic price history entries spanning the 7-month window."""
    rows: list[tuple[int, Decimal, date, date | None, str]] = []
    # Certain products undergo scheduled mid-season / Q4 price revisions
    adjustments: dict[int, list[tuple[date, Decimal, str]]] = {
        1: [(date(2026, 9, 1), money("74.99"), "Fall competitive price match")],
        3: [(date(2026, 8, 15), money("419.00"), "Back-to-school monitor markdown"),
            (date(2026, 10, 1), money("449.00"), "Standard MSRP restored")],
        4: [(date(2026, 11, 15), money("1199.00"), "Q4 holiday flagship adjustment")],
        5: [(date(2026, 7, 15), money("369.00"), "Mid-summer kitchen promotion")],
        9: [(date(2026, 10, 1), money("159.00"), "Peak winter outerwear pricing")],
        11: [(date(2026, 8, 1), money("175.00"), "Fall marathon season pricing")],
        14: [(date(2026, 9, 15), money("299.00"), "Fitness bundles price reduction")],
        17: [(date(2026, 11, 1), money("519.00"), "Q4 B2B office refresh pricing")],
        19: [(date(2026, 7, 1), money("119.00"), "Summer peripheral promo rate")],
        22: [(date(2026, 10, 15), money("199.00"), "Holiday beauty seasonal price")],
    }

    for p in PRODUCTS:
        changes = sorted(adjustments.get(p.product_id, []), key=lambda x: x[0])
        if not changes:
            rows.append((p.product_id, p.base_price, date(2026, 5, 1), None, "Initial catalog pricing"))
            continue

        first_change_date = changes[0][0]
        rows.append((
            p.product_id,
            p.base_price,
            date(2026, 5, 1),
            first_change_date - timedelta(days=1),
            "Initial catalog pricing",
        ))
        for idx, (eff_from, price, reason) in enumerate(changes):
            eff_to = changes[idx + 1][0] - timedelta(days=1) if idx + 1 < len(changes) else None
            rows.append((p.product_id, price, eff_from, eff_to, reason))
    return rows


def lookup_unit_price(
    price_history: list[tuple[int, Decimal, date, date | None, str]],
    product_id: int,
    on_date: date,
) -> Decimal:
    """Resolve the active catalog price for a product on a specific order date."""
    for pid, unit_price, eff_from, eff_to, _ in price_history:
        if pid == product_id and eff_from <= on_date and (eff_to is None or on_date <= eff_to):
            return unit_price
    raise ValueError(f"Missing price history for product_id={product_id} on {on_date}")


def monthly_daily_order_range(month: int) -> tuple[int, int]:
    """Return realistic min/max orders per day by month (seasonality curve)."""
    return {
        6: (6, 11),   # June: summer baseline
        7: (7, 12),   # July: mid-summer growth
        8: (9, 15),   # August: back-to-school ramp
        9: (8, 14),   # September: steady fall
        10: (8, 13),  # October: pre-holiday
        11: (12, 22), # November: Black Friday / Cyber Week surge
        12: (11, 18), # December (1..8): strong holiday shopping
    }[month]


def generate() -> None:
    rng = random.Random(SEED)
    price_history = build_price_history()

    lines: list[str] = [
        "-- =============================================================================",
        "-- Generated Deterministic E-Commerce Seed Data (June 2026 - December 2026)",
        "-- =============================================================================",
        "",
        "BEGIN;",
        "",
        "-- Categories",
    ]

    for cid, name, slug, desc in CATEGORIES:
        lines.append(
            f"INSERT INTO categories (category_id, name, slug, description) "
            f"VALUES ({cid}, {sql_str(name)}, {sql_str(slug)}, {sql_str(desc)});"
        )

    lines.append("\n-- Products (multiple categories and price tiers: $24.99 to $1,299.00)")
    for p in PRODUCTS:
        lines.append(
            "INSERT INTO products (product_id, sku, name, category_id, brand, unit_cost, base_price, price_tier, weight_kg, is_active) "
            f"VALUES ({p.product_id}, {sql_str(p.sku)}, {sql_str(p.name)}, {p.category_id}, {sql_str(p.brand)}, "
            f"{p.unit_cost}, {p.base_price}, {sql_str(p.price_tier)}, {p.weight_kg}, TRUE);"
        )

    lines.append("\n-- Product Price History")
    for idx, (pid, u_price, eff_from, eff_to, reason) in enumerate(price_history, start=1):
        eff_to_sql = sql_str(eff_to.isoformat()) if eff_to else "NULL"
        lines.append(
            "INSERT INTO product_price_history (price_history_id, product_id, unit_price, effective_from, effective_to, reason) "
            f"VALUES ({idx}, {pid}, {u_price}, {sql_str(eff_from.isoformat())}, {eff_to_sql}, {sql_str(reason)});"
        )

    lines.append("\n-- Warehouses")
    for wid, code, name, region, country in WAREHOUSES:
        lines.append(
            "INSERT INTO warehouses (warehouse_id, code, name, region, country) "
            f"VALUES ({wid}, {sql_str(code)}, {sql_str(name)}, {sql_str(region)}, {sql_str(country)});"
        )

    lines.append("\n-- Inventory")
    inv_id = 1
    for wid, *_ in WAREHOUSES:
        for p in PRODUCTS:
            stock = rng.randint(35, 420) if p.price_tier in ("budget", "mid_range") else rng.randint(15, 160)
            reorder = 40 if p.price_tier == "budget" else 20
            lines.append(
                "INSERT INTO inventory (inventory_id, warehouse_id, product_id, stock_on_hand, reorder_point) "
                f"VALUES ({inv_id}, {wid}, {p.product_id}, {stock}, {reorder});"
            )
            inv_id += 1

    lines.append("\n-- Promotions")
    for pr in PROMOTIONS:
        lines.append(
            "INSERT INTO promotions (promotion_id, promo_code, campaign_name, discount_pct, starts_at, ends_at) "
            f"VALUES ({pr.promotion_id}, {sql_str(pr.promo_code)}, {sql_str(pr.campaign_name)}, "
            f"{pr.discount_pct}, {sql_str(pr.starts_at.isoformat())}, {sql_str(pr.ends_at.isoformat())});"
        )

    # Generate 160 Customers (some signed up prior to June 2026, others acquired during the 7 months)
    lines.append("\n-- Customers (160 customers across segments & regions)")
    customers: list[tuple[int, str, date]] = []
    segments = ["consumer"] * 10 + ["smb"] * 3 + ["enterprise"] * 2 + ["vip"] * 2
    channels = ["organic_search", "paid_social", "email_campaign", "referral", "direct"]
    for cid in range(1, 161):
        fname = rng.choice(FIRST_NAMES)
        lname = rng.choice(LAST_NAMES)
        full_name = f"{fname} {lname}"
        email = f"{fname.lower()}.{lname.lower()}.{cid}@example-corp.test"
        segment = rng.choice(segments)
        channel = rng.choice(channels)
        city, state_region, country = rng.choice(CITIES)
        signup_offset = rng.randint(-180, 175)
        signup_dt = min(START_DATE + timedelta(days=signup_offset), END_DATE - timedelta(days=5))
        customers.append((cid, segment, signup_dt))
        lines.append(
            "INSERT INTO customers (customer_id, email, full_name, segment, acquisition_channel, city, state_region, country, signup_date) "
            f"VALUES ({cid}, {sql_str(email)}, {sql_str(full_name)}, {sql_str(segment)}, {sql_str(channel)}, "
            f"{sql_str(city)}, {sql_str(state_region)}, {sql_str(country)}, {sql_str(signup_dt.isoformat())});"
        )

    # Generate Orders, Order Items, Payments, and Product Reviews across 2026-06-01 .. 2026-12-08
    order_lines: list[str] = ["\n-- Orders (7 months of transactions)"]
    item_lines: list[str] = ["\n-- Order Items (multi-product sales at varied prices)"]
    payment_lines: list[str] = ["\n-- Payments"]
    review_lines: list[str] = ["\n-- Product Reviews"]

    order_id = 1
    order_item_id = 1
    payment_id = 1
    review_id = 1

    product_weights = [p.popularity_weight for p in PRODUCTS]
    status_choices = ["completed"] * 76 + ["shipped"] * 14 + ["processing"] * 3 + ["cancelled"] * 4 + ["refunded"] * 3
    payment_methods = ["credit_card", "debit_card", "upi", "net_banking", "wallet", "wire_transfer"]

    cur_date = START_DATE
    while cur_date <= END_DATE:
        low, high = monthly_daily_order_range(cur_date.month)
        # Weekend / Black Friday boosts
        is_weekend = cur_date.weekday() >= 5
        black_friday_boost = 10 if date(2026, 11, 26) <= cur_date <= date(2026, 11, 30) else 0
        daily_orders = rng.randint(low, high) + (2 if is_weekend else 0) + black_friday_boost

        active_promos = [pr for pr in PROMOTIONS if pr.starts_at <= cur_date <= pr.ends_at]

        for _ in range(daily_orders):
            eligible_customers = [c for c in customers if c[2] <= cur_date]
            cust_id, segment, _ = rng.choice(eligible_customers)

            # Warehouse selection weighted toward US hubs
            wh_id = rng.choices([1, 2, 3, 4], weights=[0.38, 0.30, 0.20, 0.12], k=1)[0]

            # Recent orders in Dec 6-8 have higher chance of 'shipped' or 'processing'
            if cur_date >= date(2026, 12, 6):
                status = rng.choices(["completed", "shipped", "processing", "cancelled"], weights=[45, 35, 16, 4], k=1)[0]
            else:
                status = rng.choice(status_choices)

            channel = "b2b_portal" if segment in ("smb", "enterprise") and rng.random() < 0.65 else rng.choices(["web", "mobile_app"], weights=[0.62, 0.38], k=1)[0]

            promo: PromoDef | None = None
            if active_promos and rng.random() < 0.55:
                promo = active_promos[0]

            order_ts = datetime(
                cur_date.year, cur_date.month, cur_date.day,
                rng.randint(7, 23), rng.randint(0, 59), rng.randint(0, 59),
                tzinfo=timezone.utc,
            )
            order_number = f"ORD-{cur_date.strftime('%Y%m')}-{order_id:05d}"

            # Pick 1 to 4 distinct products per order
            num_items = rng.choices([1, 2, 3, 4], weights=[0.42, 0.34, 0.17, 0.07], k=1)[0]
            chosen_products: list[ProductDef] = []
            while len(chosen_products) < num_items:
                candidate = rng.choices(PRODUCTS, weights=product_weights, k=1)[0]
                if candidate not in chosen_products:
                    chosen_products.append(candidate)

            subtotal = Decimal("0.00")
            total_item_discount = Decimal("0.00")
            pending_items: list[tuple[int, int, Decimal, Decimal, Decimal, Decimal]] = []

            for prod in chosen_products:
                if segment in ("smb", "enterprise"):
                    qty = rng.choices([1, 2, 3, 4, 5], weights=[0.35, 0.25, 0.20, 0.12, 0.08], k=1)[0]
                else:
                    qty = rng.choices([1, 2, 3], weights=[0.74, 0.20, 0.06], k=1)[0]

                catalog_price = lookup_unit_price(price_history, prod.product_id, cur_date)
                # Occasional VIP or bundle micro-variance (0% to -5%) so unit prices show rich real-world spread
                if segment == "vip" and rng.random() < 0.30:
                    unit_price = money(catalog_price * Decimal("0.95"))
                else:
                    unit_price = catalog_price

                gross_line = money(unit_price * qty)
                if promo:
                    item_disc = money(gross_line * (promo.discount_pct / Decimal("100")))
                elif qty >= 4:
                    # Volume tier discount (5%) for bulk orders
                    item_disc = money(gross_line * Decimal("0.05"))
                else:
                    item_disc = Decimal("0.00")

                line_total = money(gross_line - item_disc)
                subtotal = money(subtotal + gross_line)
                total_item_discount = money(total_item_discount + item_disc)
                pending_items.append((prod.product_id, qty, unit_price, prod.unit_cost, item_disc, line_total))

            net_merch = money(subtotal - total_item_discount)
            shipping = Decimal("0.00") if net_merch >= Decimal("100.00") or segment == "vip" else Decimal("9.99")
            tax = money(net_merch * Decimal("0.0825"))
            total_amount = money(net_merch + shipping + tax)

            promo_sql = str(promo.promotion_id) if promo else "NULL"
            order_lines.append(
                "INSERT INTO orders (order_id, order_number, customer_id, warehouse_id, promotion_id, order_status, sales_channel, order_date, subtotal_amount, discount_amount, shipping_amount, tax_amount, total_amount) "
                f"VALUES ({order_id}, {sql_str(order_number)}, {cust_id}, {wh_id}, {promo_sql}, {sql_str(status)}, {sql_str(channel)}, "
                f"{sql_str(order_ts.isoformat())}, {subtotal}, {total_item_discount}, {shipping}, {tax}, {total_amount});"
            )

            for pid, qty, u_price, u_cost, i_disc, l_total in pending_items:
                item_lines.append(
                    "INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price_at_sale, unit_cost_at_sale, item_discount, line_total) "
                    f"VALUES ({order_item_id}, {order_id}, {pid}, {qty}, {u_price}, {u_cost}, {i_disc}, {l_total});"
                )
                # Generate reviews on ~28% of completed items
                if status == "completed" and rng.random() < 0.28:
                    rating = rng.choices([5, 4, 3, 2, 1], weights=[0.52, 0.30, 0.11, 0.05, 0.02], k=1)[0]
                    title = rng.choice(REVIEW_TITLES[rating])
                    rev_ts = min(
                        order_ts + timedelta(days=rng.randint(3, 18)),
                        datetime(2026, 12, 8, 23, 59, tzinfo=timezone.utc),
                    )
                    review_lines.append(
                        "INSERT INTO product_reviews (review_id, product_id, customer_id, order_id, rating, review_title, review_body, reviewed_at) "
                        f"VALUES ({review_id}, {pid}, {cust_id}, {order_id}, {rating}, {sql_str(title)}, "
                        f"{sql_str(f'Verified purchase review for order {order_number}.')}, {sql_str(rev_ts.isoformat())});"
                    )
                    review_id += 1
                order_item_id += 1

            # Payment record
            if segment in ("enterprise", "smb") and rng.random() < 0.35:
                pay_method = "wire_transfer"
            else:
                pay_method = rng.choice(payment_methods[:5])

            if status in ("completed", "shipped"):
                pay_status = "captured"
                paid_at_sql = sql_str((order_ts + timedelta(minutes=rng.randint(1, 15))).isoformat())
            elif status == "processing":
                pay_status = "pending"
                paid_at_sql = "NULL"
            elif status == "refunded":
                pay_status = "refunded"
                paid_at_sql = sql_str((order_ts + timedelta(minutes=2)).isoformat())
            else:
                pay_status = "failed"
                paid_at_sql = "NULL"

            payment_lines.append(
                "INSERT INTO payments (payment_id, order_id, payment_method, payment_status, amount_paid, paid_at) "
                f"VALUES ({payment_id}, {order_id}, {sql_str(pay_method)}, {sql_str(pay_status)}, {total_amount}, {paid_at_sql});"
            )
            payment_id += 1
            order_id += 1

        cur_date += timedelta(days=1)

    lines.extend(order_lines)
    lines.extend(item_lines)
    lines.extend(payment_lines)
    lines.extend(review_lines)

    # Sync PostgreSQL sequences after explicit ID inserts
    lines.extend([
        "",
        "-- Synchronize sequences for subsequent inserts",
        "SELECT setval(pg_get_serial_sequence('categories', 'category_id'), COALESCE((SELECT MAX(category_id) FROM categories), 1));",
        "SELECT setval(pg_get_serial_sequence('products', 'product_id'), COALESCE((SELECT MAX(product_id) FROM products), 1));",
        "SELECT setval(pg_get_serial_sequence('product_price_history', 'price_history_id'), COALESCE((SELECT MAX(price_history_id) FROM product_price_history), 1));",
        "SELECT setval(pg_get_serial_sequence('warehouses', 'warehouse_id'), COALESCE((SELECT MAX(warehouse_id) FROM warehouses), 1));",
        "SELECT setval(pg_get_serial_sequence('inventory', 'inventory_id'), COALESCE((SELECT MAX(inventory_id) FROM inventory), 1));",
        "SELECT setval(pg_get_serial_sequence('promotions', 'promotion_id'), COALESCE((SELECT MAX(promotion_id) FROM promotions), 1));",
        "SELECT setval(pg_get_serial_sequence('customers', 'customer_id'), COALESCE((SELECT MAX(customer_id) FROM customers), 1));",
        "SELECT setval(pg_get_serial_sequence('orders', 'order_id'), COALESCE((SELECT MAX(order_id) FROM orders), 1));",
        "SELECT setval(pg_get_serial_sequence('order_items', 'order_item_id'), COALESCE((SELECT MAX(order_item_id) FROM order_items), 1));",
        "SELECT setval(pg_get_serial_sequence('payments', 'payment_id'), COALESCE((SELECT MAX(payment_id) FROM payments), 1));",
        "SELECT setval(pg_get_serial_sequence('product_reviews', 'review_id'), COALESCE((SELECT MAX(review_id) FROM product_reviews), 1));",
        "",
        "COMMIT;",
        "",
    ])

    OUTPUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(
        f"Generated {OUTPUT_PATH.name}: "
        f"{len(CATEGORIES)} categories, {len(PRODUCTS)} products, "
        f"{order_id - 1} orders, {order_item_id - 1} order_items, "
        f"{payment_id - 1} payments, {review_id - 1} reviews."
    )


if __name__ == "__main__":
    generate()
