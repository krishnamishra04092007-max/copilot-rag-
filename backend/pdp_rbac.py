"""Policy Decision Point (PDP) for Enterprise E-Commerce RBAC.

Defines the 3 v1 roles (`intern`, `analyst`, `manager`), SQL query templates with
per-role column projections, pgvector RAG chunk scopes, and pre-retrieval topic
guards so unauthorized requests are denied before touching restricted data or LLM.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

ROLES: tuple[str, ...] = ("intern", "analyst", "manager")

ROLE_PROFILES: dict[str, dict[str, Any]] = {
    "intern": {
        "title": "Intern (Catalog & Public Trend Viewer)",
        "short_badge": "Public catalog, promos & non-sensitive trends",
        "summary": "Public catalog, promotions, product reviews, and non-sensitive revenue/product trends (no cost, margin, inventory, raw orders, or PII).",
        "allowed_resources": [
            "categories",
            "products (public columns, no unit_cost)",
            "promotions",
            "product_reviews",
            "v_monthly_revenue_trend",
            "v_monthly_product_sales (no gross_profit / internal pricing)",
        ],
        "denied_resources": [
            "customers (PII)",
            "payments",
            "product_price_history",
            "warehouses & inventory",
            "orders, order_items, v_sales_summary",
            "audit_logs",
        ],
    },
    "analyst": {
        "title": "Analyst (Commercial & Operations Analyst)",
        "short_badge": "Sales analytics, price history & warehouse stock",
        "summary": "Everything in intern plus commercial analytics, price history, warehouse inventory, order line-items, and aggregated customer segments (no raw customer PII, payments, or audit_logs).",
        "allowed_resources": [
            "All intern resources",
            "v_sales_summary (customer_id omitted)",
            "v_monthly_product_sales (full metrics)",
            "product_price_history",
            "warehouses & inventory",
            "orders & order_items (no customer_id)",
        ],
        "denied_resources": [
            "customers (raw PII: emails, names, addresses)",
            "payments (raw transactions/settlements)",
            "audit_logs",
        ],
    },
    "manager": {
        "title": "Manager (Full Business Manager)",
        "short_badge": "Full access: all 11 tables, 3 views, PII & audit_logs",
        "summary": "Full read access across all 11 tables, all 3 analytical views, customers, payments, warehouses, inventory, and audit_logs.",
        "allowed_resources": [
            "All 11 PostgreSQL tables (including customers, payments, audit_logs)",
            "All 3 analytical views (v_sales_summary, v_monthly_product_sales, v_monthly_revenue_trend)",
            "All RAG vector scopes",
        ],
        "denied_resources": [],
    },
}

INTERN_SCHEMA_RELATIONS: tuple[str, ...] = (
    "categories",
    "products",
    "promotions",
    "product_reviews",
    "v_monthly_revenue_trend",
    "v_monthly_product_sales",
)

ANALYST_SCHEMA_RELATIONS: tuple[str, ...] = INTERN_SCHEMA_RELATIONS + (
    "v_sales_summary",
    "product_price_history",
    "warehouses",
    "inventory",
    "orders",
    "order_items",
)

MANAGER_SCHEMA_RELATIONS: tuple[str, ...] = ANALYST_SCHEMA_RELATIONS + (
    "customers",
    "payments",
    "audit_logs",
)

RAG_DOC_TYPES_BY_ROLE: dict[str, tuple[str, ...]] = {
    "intern": ("product", "promotions", "monthly_sales", "schema"),
    "analyst": ("product", "product_ops", "promotions", "monthly_sales", "customer_segments", "schema"),
    "manager": (
        "product",
        "product_ops",
        "promotions",
        "monthly_sales",
        "customer_segments",
        "customer_pii",
        "payments",
        "schema",
    ),
}

SCHEMA_RELATIONS_BY_ROLE: dict[str, tuple[str, ...]] = {
    "intern": INTERN_SCHEMA_RELATIONS,
    "analyst": ANALYST_SCHEMA_RELATIONS,
    "manager": MANAGER_SCHEMA_RELATIONS,
}

# Pre-retrieval topic rules evaluated before hitting pgvector or gemma4.
RESTRICTED_TOPIC_RULES: dict[str, list[tuple[re.Pattern[str], str]]] = {
    "intern": [
        (
            re.compile(r"\b(customer|customers|email|emails|address|addresses|phone|pii|client list|customer segment)\b", re.I),
            "Intern role cannot access customer PII, identities, or customer segment records.",
        ),
        (
            re.compile(r"\b(payment|payments|credit card|debit card|upi|wire transfer|net banking|wallet|settlement|paid_at|amount_paid)\b", re.I),
            "Intern role cannot access payment methods or financial settlement records.",
        ),
        (
            re.compile(r"\b(unit cost|unit_cost|cost price|margin|gross profit|total_gross_profit|profitability|price history|price_history|markdown history)\b", re.I),
            "Intern role cannot access unit costs, profit margins, or internal price history.",
        ),
        (
            re.compile(r"\b(warehouse|warehouses|inventory|stock|stock_on_hand|reorder_point)\b", re.I),
            "Intern role cannot access warehouse locations or inventory stock internals.",
        ),
        (
            re.compile(r"\b(order_items|order items|raw orders|v_sales_summary|sales_summary|line_total|unit_price_at_sale)\b", re.I),
            "Intern role cannot access raw orders, order line items, or granular sales_summary records.",
        ),
        (
            re.compile(r"\b(audit_log|audit_logs|audit log)\b", re.I),
            "Intern role cannot access RBAC audit_logs.",
        ),
    ],
    "analyst": [
        (
            re.compile(r"\b(email|emails|address|addresses|full_name|customer pii|customer list|customer record|customers table|pii|identities)\b", re.I),
            "Analyst role cannot access raw customer PII (names, emails, or addresses).",
        ),
        (
            re.compile(r"\b(payment|payments|credit card|debit card|upi|wire transfer|net banking|wallet|settlement|payment_status|amount_paid|paid_at)\b", re.I),
            "Analyst role cannot access raw payment transaction or settlement details.",
        ),
        (
            re.compile(r"\b(audit_log|audit_logs|audit log)\b", re.I),
            "Analyst role cannot access RBAC audit_logs (manager only).",
        ),
    ],
    "manager": [],
}


@dataclass(frozen=True)
class SQLQueryTemplate:
    """Declarative SQL query template with per-role column projections."""

    query_id: str
    title: str
    description: str
    resource: str
    from_clause: str
    where_clause: str
    order_by: str
    default_limit: int
    columns_by_role: dict[str, list[tuple[str, str]]]


SQL_TEMPLATES: dict[str, SQLQueryTemplate] = {
    "public_catalog": SQLQueryTemplate(
        query_id="public_catalog",
        title="Product Catalog & Price Tiers",
        description="Products with category and pricing tier (unit_cost hidden from intern).",
        resource="products",
        from_clause="products p JOIN categories c ON c.category_id = p.category_id",
        where_clause="",
        order_by="p.base_price DESC",
        default_limit=24,
        columns_by_role={
            "intern": [
                ("p.sku", "sku"),
                ("p.name", "product_name"),
                ("c.name", "category"),
                ("p.brand", "brand"),
                ("p.price_tier", "price_tier"),
                ("p.base_price", "base_price"),
            ],
            "analyst": [
                ("p.product_id", "product_id"),
                ("p.sku", "sku"),
                ("p.name", "product_name"),
                ("c.name", "category"),
                ("p.brand", "brand"),
                ("p.price_tier", "price_tier"),
                ("p.base_price", "base_price"),
                ("p.unit_cost", "unit_cost"),
                ("(p.base_price - p.unit_cost)", "base_margin"),
            ],
            "manager": [
                ("p.product_id", "product_id"),
                ("p.sku", "sku"),
                ("p.name", "product_name"),
                ("c.name", "category"),
                ("p.brand", "brand"),
                ("p.price_tier", "price_tier"),
                ("p.base_price", "base_price"),
                ("p.unit_cost", "unit_cost"),
                ("(p.base_price - p.unit_cost)", "base_margin"),
                ("p.is_active", "is_active"),
            ],
        },
    ),
    "promotions_overview": SQLQueryTemplate(
        query_id="promotions_overview",
        title="Promotional Campaigns",
        description="Active and historical promotional discount campaigns.",
        resource="promotions",
        from_clause="promotions pr",
        where_clause="",
        order_by="pr.starts_at",
        default_limit=20,
        columns_by_role={
            role: [
                ("pr.promo_code", "promo_code"),
                ("pr.campaign_name", "campaign_name"),
                ("pr.discount_pct", "discount_pct"),
                ("pr.starts_at", "starts_at"),
                ("pr.ends_at", "ends_at"),
            ]
            for role in ROLES
        },
    ),
    "product_reviews_summary": SQLQueryTemplate(
        query_id="product_reviews_summary",
        title="Product Reviews (Verified Purchases)",
        description="Recent customer ratings and review titles (customer PII hidden for intern/analyst).",
        resource="product_reviews",
        from_clause=(
            "product_reviews r "
            "JOIN products p ON p.product_id = r.product_id "
            "JOIN customers c ON c.customer_id = r.customer_id"
        ),
        where_clause="",
        order_by="r.reviewed_at DESC",
        default_limit=25,
        columns_by_role={
            "intern": [
                ("p.sku", "sku"),
                ("p.name", "product_name"),
                ("r.rating", "rating"),
                ("r.review_title", "review_title"),
                ("r.reviewed_at::date", "reviewed_date"),
            ],
            "analyst": [
                ("p.sku", "sku"),
                ("p.name", "product_name"),
                ("r.rating", "rating"),
                ("r.review_title", "review_title"),
                ("c.segment", "customer_segment"),
                ("r.reviewed_at::date", "reviewed_date"),
            ],
            "manager": [
                ("r.review_id", "review_id"),
                ("p.sku", "sku"),
                ("p.name", "product_name"),
                ("c.full_name", "customer_name"),
                ("r.rating", "rating"),
                ("r.review_title", "review_title"),
                ("r.reviewed_at", "reviewed_at"),
            ],
        },
    ),
    "monthly_revenue_trend": SQLQueryTemplate(
        query_id="monthly_revenue_trend",
        title="Monthly Revenue Trend (7 Months)",
        description="Monthly sales totals and MoM growth across 2026-06 to 2026-12.",
        resource="v_monthly_revenue_trend",
        from_clause="v_monthly_revenue_trend m",
        where_clause="",
        order_by="m.sales_month",
        default_limit=12,
        columns_by_role={
            "intern": [
                ("m.sales_month", "sales_month"),
                ("m.total_orders", "total_orders"),
                ("m.net_merchandise_sales", "net_merchandise_sales"),
                ("m.avg_order_value", "avg_order_value"),
            ],
            "analyst": [
                ("m.sales_month", "sales_month"),
                ("m.total_orders", "total_orders"),
                ("m.unique_customers", "unique_customers"),
                ("m.net_merchandise_sales", "net_merchandise_sales"),
                ("m.gross_billed_amount", "gross_billed_amount"),
                ("m.avg_order_value", "avg_order_value"),
                ("m.mom_growth_pct", "mom_growth_pct"),
            ],
            "manager": [
                ("m.sales_month", "sales_month"),
                ("m.total_orders", "total_orders"),
                ("m.unique_customers", "unique_customers"),
                ("m.net_merchandise_sales", "net_merchandise_sales"),
                ("m.gross_billed_amount", "gross_billed_amount"),
                ("m.avg_order_value", "avg_order_value"),
                ("m.prev_month_sales", "prev_month_sales"),
                ("m.mom_growth_pct", "mom_growth_pct"),
            ],
        },
    ),
    "monthly_product_sales": SQLQueryTemplate(
        query_id="monthly_product_sales",
        title="Monthly Product Sales",
        description="Per-month product sales (cost/margin columns hidden from intern).",
        resource="v_monthly_product_sales",
        from_clause="v_monthly_product_sales mp",
        where_clause="",
        order_by="mp.sales_month DESC, mp.total_revenue DESC",
        default_limit=30,
        columns_by_role={
            "intern": [
                ("mp.sales_month", "sales_month"),
                ("mp.category_name", "category_name"),
                ("mp.sku", "sku"),
                ("mp.product_name", "product_name"),
                ("mp.price_tier", "price_tier"),
                ("mp.units_sold", "units_sold"),
                ("mp.total_revenue", "total_revenue"),
            ],
            "analyst": [
                ("mp.sales_month", "sales_month"),
                ("mp.category_name", "category_name"),
                ("mp.sku", "sku"),
                ("mp.product_name", "product_name"),
                ("mp.price_tier", "price_tier"),
                ("mp.order_count", "order_count"),
                ("mp.units_sold", "units_sold"),
                ("mp.avg_selling_price", "avg_selling_price"),
                ("mp.total_revenue", "total_revenue"),
                ("mp.total_gross_profit", "total_gross_profit"),
            ],
            "manager": [
                ("mp.sales_month", "sales_month"),
                ("mp.category_name", "category_name"),
                ("mp.sku", "sku"),
                ("mp.product_name", "product_name"),
                ("mp.price_tier", "price_tier"),
                ("mp.order_count", "order_count"),
                ("mp.units_sold", "units_sold"),
                ("mp.min_selling_price", "min_selling_price"),
                ("mp.avg_selling_price", "avg_selling_price"),
                ("mp.max_selling_price", "max_selling_price"),
                ("mp.total_revenue", "total_revenue"),
                ("mp.total_gross_profit", "total_gross_profit"),
            ],
        },
    ),
    "sales_summary": SQLQueryTemplate(
        query_id="sales_summary",
        title="Granular Sales Summary View",
        description="Line-item commercial sales view (analyst & manager only; customer_id masked for analyst).",
        resource="v_sales_summary",
        from_clause="v_sales_summary vs",
        where_clause="",
        order_by="vs.order_date DESC",
        default_limit=25,
        columns_by_role={
            "analyst": [
                ("vs.order_number", "order_number"),
                ("vs.sales_month", "sales_month"),
                ("vs.sales_channel", "sales_channel"),
                ("vs.customer_segment", "customer_segment"),
                ("vs.customer_country", "customer_country"),
                ("vs.warehouse_code", "warehouse_code"),
                ("vs.sku", "sku"),
                ("vs.product_name", "product_name"),
                ("vs.quantity", "quantity"),
                ("vs.unit_price_at_sale", "unit_price_at_sale"),
                ("vs.net_item_revenue", "net_item_revenue"),
                ("vs.gross_profit", "gross_profit"),
            ],
            "manager": [
                ("vs.order_id", "order_id"),
                ("vs.order_number", "order_number"),
                ("vs.order_date", "order_date"),
                ("vs.customer_id", "customer_id"),
                ("vs.customer_segment", "customer_segment"),
                ("vs.warehouse_code", "warehouse_code"),
                ("vs.promo_code", "promo_code"),
                ("vs.sku", "sku"),
                ("vs.quantity", "quantity"),
                ("vs.unit_price_at_sale", "unit_price_at_sale"),
                ("vs.unit_cost_at_sale", "unit_cost_at_sale"),
                ("vs.net_item_revenue", "net_item_revenue"),
                ("vs.gross_profit", "gross_profit"),
            ],
        },
    ),
    "price_history": SQLQueryTemplate(
        query_id="price_history",
        title="Product Price History",
        description="Internal catalog price revisions and markdown dates (analyst & manager only).",
        resource="product_price_history",
        from_clause="product_price_history ph JOIN products p ON p.product_id = ph.product_id",
        where_clause="",
        order_by="ph.effective_from DESC, p.sku",
        default_limit=35,
        columns_by_role={
            role: [
                ("p.sku", "sku"),
                ("p.name", "product_name"),
                ("ph.unit_price", "unit_price"),
                ("ph.effective_from", "effective_from"),
                ("ph.effective_to", "effective_to"),
                ("ph.reason", "reason"),
            ]
            for role in ("analyst", "manager")
        },
    ),
    "inventory_levels": SQLQueryTemplate(
        query_id="inventory_levels",
        title="Warehouse Inventory Levels",
        description="Stock on hand and reorder thresholds per warehouse (analyst & manager only).",
        resource="inventory",
        from_clause=(
            "inventory i "
            "JOIN warehouses w ON w.warehouse_id = i.warehouse_id "
            "JOIN products p ON p.product_id = i.product_id"
        ),
        where_clause="",
        order_by="i.stock_on_hand ASC",
        default_limit=30,
        columns_by_role={
            role: [
                ("w.code", "warehouse_code"),
                ("w.region", "region"),
                ("p.sku", "sku"),
                ("p.name", "product_name"),
                ("i.stock_on_hand", "stock_on_hand"),
                ("i.reorder_point", "reorder_point"),
            ]
            for role in ("analyst", "manager")
        },
    ),
    "orders_line_items": SQLQueryTemplate(
        query_id="orders_line_items",
        title="Orders & Line Items (65 Selling Prices)",
        description="Order header and item pricing records (customer_id omitted for analyst).",
        resource="orders+order_items",
        from_clause=(
            "order_items oi "
            "JOIN orders o ON o.order_id = oi.order_id "
            "JOIN products p ON p.product_id = oi.product_id"
        ),
        where_clause="",
        order_by="o.order_date DESC, oi.order_item_id DESC",
        default_limit=25,
        columns_by_role={
            "analyst": [
                ("o.order_number", "order_number"),
                ("o.order_status", "order_status"),
                ("o.sales_channel", "sales_channel"),
                ("o.order_date::date", "order_date"),
                ("p.sku", "sku"),
                ("oi.quantity", "quantity"),
                ("oi.unit_price_at_sale", "unit_price_at_sale"),
                ("oi.item_discount", "item_discount"),
                ("oi.line_total", "line_total"),
            ],
            "manager": [
                ("o.order_id", "order_id"),
                ("o.order_number", "order_number"),
                ("o.customer_id", "customer_id"),
                ("o.order_status", "order_status"),
                ("o.sales_channel", "sales_channel"),
                ("o.order_date", "order_date"),
                ("p.sku", "sku"),
                ("oi.quantity", "quantity"),
                ("oi.unit_price_at_sale", "unit_price_at_sale"),
                ("oi.unit_cost_at_sale", "unit_cost_at_sale"),
                ("oi.item_discount", "item_discount"),
                ("oi.line_total", "line_total"),
            ],
        },
    ),
    "customer_pii": SQLQueryTemplate(
        query_id="customer_pii",
        title="Customer PII Records",
        description="Customer full names, emails, cities, and acquisition channels (manager only).",
        resource="customers",
        from_clause="customers c",
        where_clause="",
        order_by="c.customer_id",
        default_limit=25,
        columns_by_role={
            "manager": [
                ("c.customer_id", "customer_id"),
                ("c.full_name", "full_name"),
                ("c.email", "email"),
                ("c.segment", "segment"),
                ("c.city", "city"),
                ("c.country", "country"),
                ("c.signup_date", "signup_date"),
            ],
        },
    ),
    "payment_transactions": SQLQueryTemplate(
        query_id="payment_transactions",
        title="Payment Transactions & Settlements",
        description="Raw payment methods, statuses, amounts, and settlement timestamps (manager only).",
        resource="payments",
        from_clause="payments pay JOIN orders o ON o.order_id = pay.order_id",
        where_clause="",
        order_by="pay.payment_id DESC",
        default_limit=25,
        columns_by_role={
            "manager": [
                ("pay.payment_id", "payment_id"),
                ("o.order_number", "order_number"),
                ("pay.payment_method", "payment_method"),
                ("pay.payment_status", "payment_status"),
                ("pay.amount_paid", "amount_paid"),
                ("pay.paid_at", "paid_at"),
            ],
        },
    ),
    "audit_logs_view": SQLQueryTemplate(
        query_id="audit_logs_view",
        title="RBAC Audit Logs",
        description="PEP allow/deny audit trail (manager only).",
        resource="audit_logs",
        from_clause="audit_logs a",
        where_clause="",
        order_by="a.event_ts DESC, a.audit_id DESC",
        default_limit=50,
        columns_by_role={
            "manager": [
                ("a.audit_id", "audit_id"),
                ("a.event_ts", "event_ts"),
                ("a.actor_role", "actor_role"),
                ("a.action", "action"),
                ("a.resource", "resource"),
                ("a.decision", "decision"),
                ("a.reason", "reason"),
                ("a.result_count", "result_count"),
            ],
        },
    ),
}


@dataclass(frozen=True)
class PolicyDecision:
    """Result returned by the PDP for an authorization check."""

    allowed: bool
    role: str
    action: str
    resource: str
    reason: str
    allowed_doc_types: tuple[str, ...] = ()
    allowed_schema_relations: tuple[str, ...] = ()
    projected_columns: tuple[str, ...] = ()


def validate_role(role: str) -> str:
    """Normalize and validate that a role belongs to v1 ROLES."""
    normalized = role.strip().lower()
    if normalized not in ROLES:
        raise ValueError(f"Unknown role '{role}'. Expected one of: {', '.join(ROLES)}")
    return normalized


def evaluate_sql_access(role: str, query_id: str) -> PolicyDecision:
    """Decide whether `role` may execute SQL template `query_id` and which columns are visible."""
    role = validate_role(role)
    tmpl = SQL_TEMPLATES.get(query_id)
    if tmpl is None:
        return PolicyDecision(
            allowed=False,
            role=role,
            action="sql_query",
            resource=query_id,
            reason=f"Unknown SQL template '{query_id}'.",
        )

    role_cols = tmpl.columns_by_role.get(role)
    if not role_cols:
        return PolicyDecision(
            allowed=False,
            role=role,
            action="sql_query",
            resource=tmpl.resource,
            reason=f"Role '{role}' is denied access to '{tmpl.resource}' ({query_id}).",
        )

    return PolicyDecision(
        allowed=True,
        role=role,
        action="sql_query",
        resource=tmpl.resource,
        reason=f"Role '{role}' permitted on '{tmpl.resource}' with {len(role_cols)} projected columns.",
        projected_columns=tuple(alias for _, alias in role_cols),
    )


def build_projected_sql(role: str, query_id: str, limit: int | None = None) -> tuple[str, list[str]]:
    """Build a parameterized-safe SELECT query containing only PDP-approved columns."""
    role = validate_role(role)
    tmpl = SQL_TEMPLATES[query_id]
    role_cols = tmpl.columns_by_role[role]
    select_exprs = ", ".join(f"{expr} AS {alias}" for expr, alias in role_cols)
    aliases = [alias for _, alias in role_cols]

    row_limit = tmpl.default_limit if limit is None else max(1, min(int(limit), 200))
    where_sql = f" WHERE {tmpl.where_clause}" if tmpl.where_clause else ""
    sql = (
        f"SELECT {select_exprs} "
        f"FROM {tmpl.from_clause}"
        f"{where_sql} "
        f"ORDER BY {tmpl.order_by} "
        f"LIMIT {row_limit}"
    )
    return sql, aliases


def evaluate_rag_access(
    role: str,
    query_text: str,
    requested_doc_type: str | None = None,
) -> PolicyDecision:
    """Evaluate whether a role may run a RAG search/ask and determine allowed vector scopes."""
    role = validate_role(role)
    allowed_docs = RAG_DOC_TYPES_BY_ROLE[role]
    allowed_relations = SCHEMA_RELATIONS_BY_ROLE[role]

    if requested_doc_type and requested_doc_type not in allowed_docs:
        return PolicyDecision(
            allowed=False,
            role=role,
            action="rag_query",
            resource=f"rag_chunks:{requested_doc_type}",
            reason=f"Role '{role}' cannot query restricted RAG doc_type '{requested_doc_type}'.",
        )

    for pattern, deny_reason in RESTRICTED_TOPIC_RULES[role]:
        if pattern.search(query_text):
            return PolicyDecision(
                allowed=False,
                role=role,
                action="rag_query",
                resource=f"rag_chunks:{requested_doc_type or 'all'}",
                reason=deny_reason,
            )

    return PolicyDecision(
        allowed=True,
        role=role,
        action="rag_query",
        resource=f"rag_chunks:{requested_doc_type or f'{role}_scope'}",
        reason=f"Role '{role}' permitted to search doc_types={list(allowed_docs)}.",
        allowed_doc_types=allowed_docs,
        allowed_schema_relations=allowed_relations,
    )


def get_role_matrix() -> dict[str, Any]:
    """Return a JSON-serializable overview of roles, permissions, and SQL templates."""
    templates_summary = []
    for qid, tmpl in SQL_TEMPLATES.items():
        templates_summary.append(
            {
                "query_id": qid,
                "title": tmpl.title,
                "description": tmpl.description,
                "resource": tmpl.resource,
                "access_by_role": {
                    r: {
                        "allowed": r in tmpl.columns_by_role,
                        "columns": [alias for _, alias in tmpl.columns_by_role.get(r, [])],
                    }
                    for r in ROLES
                },
            }
        )
    return {
        "roles": ROLE_PROFILES,
        "rag_doc_types_by_role": {r: list(v) for r, v in RAG_DOC_TYPES_BY_ROLE.items()},
        "schema_relations_by_role": {r: list(v) for r, v in SCHEMA_RELATIONS_BY_ROLE.items()},
        "sql_templates": templates_summary,
    }
