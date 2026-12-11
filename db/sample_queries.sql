-- =============================================================================
-- Sample Analytical SQL Queries for the E-Commerce PostgreSQL Database
-- =============================================================================

-- 1. Monthly Revenue, Orders, AOV, and Month-over-Month Growth (Last 6+ Months)
SELECT
    sales_month,
    total_orders,
    unique_customers,
    net_merchandise_sales,
    gross_billed_amount,
    avg_order_value,
    mom_growth_pct
FROM v_monthly_revenue_trend
ORDER BY sales_month;

-- 2. Sales Breakdown by Product and Price Tier (All-Time)
SELECT
    p.sku,
    p.name AS product_name,
    cat.name AS category,
    p.price_tier,
    p.base_price,
    COUNT(DISTINCT oi.unit_price_at_sale) AS distinct_selling_prices,
    MIN(oi.unit_price_at_sale) AS min_unit_price_sold,
    MAX(oi.unit_price_at_sale) AS max_unit_price_sold,
    SUM(oi.quantity) AS units_sold,
    SUM(oi.line_total) AS net_revenue
FROM order_items oi
JOIN orders o ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
JOIN categories cat ON cat.category_id = p.category_id
WHERE o.order_status IN ('completed', 'shipped')
GROUP BY p.product_id, p.sku, p.name, cat.name, p.price_tier, p.base_price
ORDER BY net_revenue DESC;

-- 3. Monthly Sales Comparison Across Categories (Pivot-Style CTE)
WITH monthly_cat AS (
    SELECT
        sales_month,
        category_name,
        SUM(total_revenue) AS revenue,
        SUM(units_sold) AS units
    FROM v_monthly_product_sales
    GROUP BY sales_month, category_name
)
SELECT
    sales_month,
    category_name,
    units,
    revenue,
    ROUND(
        revenue * 100.0 / SUM(revenue) OVER (PARTITION BY sales_month),
        2
    ) AS pct_of_month_revenue
FROM monthly_cat
ORDER BY sales_month, revenue DESC;

-- 4. Promotional Campaign Effectiveness
SELECT
    COALESCE(pr.promo_code, 'NO_PROMO') AS promo_code,
    COALESCE(pr.campaign_name, 'Regular / Volume Pricing') AS campaign_name,
    COUNT(DISTINCT o.order_id) AS orders_count,
    SUM(o.subtotal_amount) AS gross_subtotal,
    SUM(o.discount_amount) AS total_discounts,
    SUM(o.total_amount) AS total_billed
FROM orders o
LEFT JOIN promotions pr ON pr.promotion_id = o.promotion_id
WHERE o.order_status IN ('completed', 'shipped')
GROUP BY pr.promo_code, pr.campaign_name
ORDER BY total_billed DESC;

-- 5. Top 10 Customers by Lifetime Spend & Order Frequency
SELECT
    c.customer_id,
    c.full_name,
    c.segment,
    c.country,
    COUNT(o.order_id) AS completed_orders,
    SUM(o.total_amount) AS lifetime_spend,
    ROUND(AVG(o.total_amount), 2) AS avg_order_value
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
WHERE o.order_status IN ('completed', 'shipped')
GROUP BY c.customer_id, c.full_name, c.segment, c.country
ORDER BY lifetime_spend DESC
LIMIT 10;
