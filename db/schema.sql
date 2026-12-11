-- =============================================================================
-- On-Premise E-Commerce PostgreSQL Database Schema
-- Compatible with PostgreSQL 14+ (tested target: PostgreSQL 18)
-- =============================================================================

BEGIN;

-- Clean reset for repeatable setup
DROP VIEW IF EXISTS v_monthly_revenue_trend CASCADE;
DROP VIEW IF EXISTS v_monthly_product_sales CASCADE;
DROP VIEW IF EXISTS v_sales_summary CASCADE;

DROP TABLE IF EXISTS product_reviews CASCADE;
DROP TABLE IF EXISTS payments CASCADE;
DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS inventory CASCADE;
DROP TABLE IF EXISTS product_price_history CASCADE;
DROP TABLE IF EXISTS promotions CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS categories CASCADE;
DROP TABLE IF EXISTS warehouses CASCADE;
DROP TABLE IF EXISTS customers CASCADE;

-- =============================================================================
-- 1. Core Reference & Catalog Tables
-- =============================================================================

CREATE TABLE categories (
    category_id      SERIAL PRIMARY KEY,
    name             VARCHAR(100) NOT NULL UNIQUE,
    slug             VARCHAR(100) NOT NULL UNIQUE,
    description      TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE products (
    product_id       SERIAL PRIMARY KEY,
    sku              VARCHAR(40) NOT NULL UNIQUE,
    name             VARCHAR(180) NOT NULL,
    category_id      INTEGER NOT NULL REFERENCES categories(category_id) ON UPDATE CASCADE,
    brand            VARCHAR(80) NOT NULL,
    unit_cost        NUMERIC(10, 2) NOT NULL CHECK (unit_cost >= 0),
    base_price       NUMERIC(10, 2) NOT NULL CHECK (base_price > 0),
    price_tier       VARCHAR(20) NOT NULL CHECK (price_tier IN ('budget', 'mid_range', 'premium', 'luxury')),
    weight_kg        NUMERIC(6, 2) NOT NULL DEFAULT 0.50 CHECK (weight_kg >= 0),
    is_active        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_margin_positive CHECK (base_price >= unit_cost)
);

CREATE TABLE product_price_history (
    price_history_id SERIAL PRIMARY KEY,
    product_id       INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    unit_price       NUMERIC(10, 2) NOT NULL CHECK (unit_price > 0),
    effective_from   DATE NOT NULL,
    effective_to     DATE,
    reason           VARCHAR(120) NOT NULL,
    CONSTRAINT chk_price_dates CHECK (effective_to IS NULL OR effective_to >= effective_from)
);

CREATE TABLE warehouses (
    warehouse_id     SERIAL PRIMARY KEY,
    code             VARCHAR(20) NOT NULL UNIQUE,
    name             VARCHAR(120) NOT NULL,
    region           VARCHAR(60) NOT NULL,
    country          VARCHAR(60) NOT NULL
);

CREATE TABLE inventory (
    inventory_id     SERIAL PRIMARY KEY,
    warehouse_id     INTEGER NOT NULL REFERENCES warehouses(warehouse_id) ON DELETE CASCADE,
    product_id       INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    stock_on_hand    INTEGER NOT NULL CHECK (stock_on_hand >= 0),
    reorder_point    INTEGER NOT NULL DEFAULT 25 CHECK (reorder_point >= 0),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (warehouse_id, product_id)
);

-- =============================================================================
-- 2. Customers & Marketing Promotions
-- =============================================================================

CREATE TABLE customers (
    customer_id         SERIAL PRIMARY KEY,
    email               VARCHAR(180) NOT NULL UNIQUE,
    full_name           VARCHAR(140) NOT NULL,
    segment             VARCHAR(30) NOT NULL CHECK (segment IN ('consumer', 'smb', 'enterprise', 'vip')),
    acquisition_channel VARCHAR(40) NOT NULL CHECK (acquisition_channel IN ('organic_search', 'paid_social', 'email_campaign', 'referral', 'direct')),
    city                VARCHAR(80) NOT NULL,
    state_region        VARCHAR(80) NOT NULL,
    country             VARCHAR(60) NOT NULL DEFAULT 'USA',
    signup_date         DATE NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE promotions (
    promotion_id     SERIAL PRIMARY KEY,
    promo_code       VARCHAR(40) NOT NULL UNIQUE,
    campaign_name    VARCHAR(140) NOT NULL,
    discount_pct     NUMERIC(5, 2) NOT NULL CHECK (discount_pct > 0 AND discount_pct <= 70),
    starts_at        DATE NOT NULL,
    ends_at          DATE NOT NULL,
    CONSTRAINT chk_promo_dates CHECK (ends_at >= starts_at)
);

-- =============================================================================
-- 3. Orders, Sales Line Items, Payments & Reviews
-- =============================================================================

CREATE TABLE orders (
    order_id         BIGSERIAL PRIMARY KEY,
    order_number     VARCHAR(40) NOT NULL UNIQUE,
    customer_id      INTEGER NOT NULL REFERENCES customers(customer_id) ON UPDATE CASCADE,
    warehouse_id     INTEGER NOT NULL REFERENCES warehouses(warehouse_id) ON UPDATE CASCADE,
    promotion_id     INTEGER REFERENCES promotions(promotion_id) ON UPDATE CASCADE,
    order_status     VARCHAR(25) NOT NULL CHECK (order_status IN ('completed', 'shipped', 'processing', 'cancelled', 'refunded')),
    sales_channel    VARCHAR(30) NOT NULL CHECK (sales_channel IN ('web', 'mobile_app', 'b2b_portal')),
    order_date       TIMESTAMPTZ NOT NULL,
    subtotal_amount  NUMERIC(12, 2) NOT NULL CHECK (subtotal_amount >= 0),
    discount_amount  NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    shipping_amount  NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (shipping_amount >= 0),
    tax_amount       NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    total_amount     NUMERIC(12, 2) NOT NULL CHECK (total_amount >= 0)
);

CREATE TABLE order_items (
    order_item_id      BIGSERIAL PRIMARY KEY,
    order_id           BIGINT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
    product_id         INTEGER NOT NULL REFERENCES products(product_id) ON UPDATE CASCADE,
    quantity           INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_sale NUMERIC(10, 2) NOT NULL CHECK (unit_price_at_sale > 0),
    unit_cost_at_sale  NUMERIC(10, 2) NOT NULL CHECK (unit_cost_at_sale >= 0),
    item_discount      NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (item_discount >= 0),
    line_total         NUMERIC(12, 2) NOT NULL CHECK (line_total >= 0)
);

CREATE TABLE payments (
    payment_id       BIGSERIAL PRIMARY KEY,
    order_id         BIGINT NOT NULL UNIQUE REFERENCES orders(order_id) ON DELETE CASCADE,
    payment_method   VARCHAR(30) NOT NULL CHECK (payment_method IN ('credit_card', 'debit_card', 'upi', 'net_banking', 'wire_transfer', 'wallet')),
    payment_status   VARCHAR(25) NOT NULL CHECK (payment_status IN ('captured', 'pending', 'failed', 'refunded')),
    amount_paid      NUMERIC(12, 2) NOT NULL CHECK (amount_paid >= 0),
    paid_at          TIMESTAMPTZ
);

CREATE TABLE product_reviews (
    review_id        BIGSERIAL PRIMARY KEY,
    product_id       INTEGER NOT NULL REFERENCES products(product_id) ON DELETE CASCADE,
    customer_id      INTEGER NOT NULL REFERENCES customers(customer_id) ON DELETE CASCADE,
    order_id         BIGINT NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
    rating           SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_title     VARCHAR(160) NOT NULL,
    review_body      TEXT,
    reviewed_at      TIMESTAMPTZ NOT NULL,
    UNIQUE (order_id, product_id)
);

-- =============================================================================
-- 4. Analytical & Lookup Indexes
-- =============================================================================

CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_products_price_tier ON products(price_tier);
CREATE INDEX idx_price_hist_product_dates ON product_price_history(product_id, effective_from, effective_to);
CREATE INDEX idx_customers_segment ON customers(segment);
CREATE INDEX idx_orders_order_date ON orders(order_date);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_status ON orders(order_status);
CREATE INDEX idx_order_items_order ON order_items(order_id);
CREATE INDEX idx_order_items_product ON order_items(product_id);
CREATE INDEX idx_reviews_product ON product_reviews(product_id);

-- =============================================================================
-- 5. Schema Documentation Comments (Helpful for Text-to-SQL / Knowledge Graph)
-- =============================================================================

COMMENT ON TABLE orders IS 'Customer purchase orders across web, mobile_app, and b2b_portal channels.';
COMMENT ON TABLE order_items IS 'Line-level product sales with exact unit_price_at_sale and line_total at purchase time.';
COMMENT ON TABLE product_price_history IS 'Historical price changes and seasonal markdowns per product.';
COMMENT ON COLUMN order_items.unit_price_at_sale IS 'Actual selling price per unit charged on this order before item_discount.';
COMMENT ON COLUMN order_items.line_total IS 'Net line revenue: (quantity * unit_price_at_sale) - item_discount.';

-- =============================================================================
-- 6. Reporting Views
-- =============================================================================

CREATE VIEW v_sales_summary AS
SELECT
    o.order_id,
    o.order_number,
    o.order_date,
    DATE_TRUNC('month', o.order_date)::DATE AS sales_month,
    o.order_status,
    o.sales_channel,
    c.customer_id,
    c.segment AS customer_segment,
    c.country AS customer_country,
    w.code AS warehouse_code,
    pr.promo_code,
    p.product_id,
    p.sku,
    p.name AS product_name,
    p.price_tier,
    cat.name AS category_name,
    oi.quantity,
    oi.unit_price_at_sale,
    oi.unit_cost_at_sale,
    oi.item_discount,
    oi.line_total AS net_item_revenue,
    (oi.line_total - (oi.quantity * oi.unit_cost_at_sale))::NUMERIC(12, 2) AS gross_profit
FROM order_items oi
JOIN orders o ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
JOIN categories cat ON cat.category_id = p.category_id
JOIN customers c ON c.customer_id = o.customer_id
JOIN warehouses w ON w.warehouse_id = o.warehouse_id
LEFT JOIN promotions pr ON pr.promotion_id = o.promotion_id
WHERE o.order_status IN ('completed', 'shipped');

CREATE VIEW v_monthly_product_sales AS
SELECT
    sales_month,
    category_name,
    product_id,
    sku,
    product_name,
    price_tier,
    COUNT(DISTINCT order_id) AS order_count,
    SUM(quantity) AS units_sold,
    ROUND(AVG(unit_price_at_sale), 2) AS avg_selling_price,
    MIN(unit_price_at_sale) AS min_selling_price,
    MAX(unit_price_at_sale) AS max_selling_price,
    SUM(net_item_revenue) AS total_revenue,
    SUM(gross_profit) AS total_gross_profit
FROM v_sales_summary
GROUP BY
    sales_month,
    category_name,
    product_id,
    sku,
    product_name,
    price_tier
ORDER BY sales_month, total_revenue DESC;

CREATE VIEW v_monthly_revenue_trend AS
WITH monthly AS (
    SELECT
        DATE_TRUNC('month', order_date)::DATE AS sales_month,
        COUNT(*) AS total_orders,
        COUNT(DISTINCT customer_id) AS unique_customers,
        SUM(subtotal_amount - discount_amount) AS net_merchandise_sales,
        SUM(total_amount) AS gross_billed_amount,
        ROUND(AVG(total_amount), 2) AS avg_order_value
    FROM orders
    WHERE order_status IN ('completed', 'shipped')
    GROUP BY DATE_TRUNC('month', order_date)::DATE
)
SELECT
    sales_month,
    total_orders,
    unique_customers,
    net_merchandise_sales,
    gross_billed_amount,
    avg_order_value,
    LAG(net_merchandise_sales) OVER (ORDER BY sales_month) AS prev_month_sales,
    ROUND(
        CASE
            WHEN LAG(net_merchandise_sales) OVER (ORDER BY sales_month) IS NULL THEN NULL
            WHEN LAG(net_merchandise_sales) OVER (ORDER BY sales_month) = 0 THEN NULL
            ELSE (
                (net_merchandise_sales - LAG(net_merchandise_sales) OVER (ORDER BY sales_month))
                / LAG(net_merchandise_sales) OVER (ORDER BY sales_month)
            ) * 100.0
        END,
        2
    ) AS mom_growth_pct
FROM monthly
ORDER BY sales_month;

COMMIT;
