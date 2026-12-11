"""Database-connected RAG pipeline with chunking, Ollama embeddings, and pgvector.

Connects to the PostgreSQL e-commerce database (`ecommerce_db`), extracts
schema metadata, product catalogs, price histories, customer reviews, and
monthly sales reports, splits them into overlapping chunks, computes 768-dim
embeddings via Ollama (`nomic-embed-text`), stores them in PostgreSQL
(`pgvector` `rag_chunks` table), and answers questions via vector similarity
retrieval + Ollama (`gemma4:12b`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import numpy as np
import pg8000.dbapi
import requests

OLLAMA = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
CHAT_MODEL = os.getenv("CHAT_MODEL", "gemma4:12b")
EMBED_DIM = 768

PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "ecommerce_db")
PG_USER = os.getenv("POSTGRES_USER", "postgres")
PG_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")

VECTOR_SCHEMA_PATH = Path(__file__).resolve().parent / "db" / "vector_schema.sql"


@dataclass(frozen=True)
class SourceDocument:
    """Logical document extracted from PostgreSQL prior to chunking."""

    doc_key: str
    doc_type: str
    source_table: str
    text: str
    metadata: dict[str, Any]


@dataclass(frozen=True)
class TextChunk:
    """Chunked slice of a SourceDocument ready for embedding and vector storage."""

    doc_key: str
    doc_type: str
    source_table: str
    chunk_index: int
    total_chunks: int
    content: str
    content_hash: str
    metadata: dict[str, Any]


def _ollama_session() -> requests.Session:
    """Return an HTTP session that bypasses env proxies for local Ollama hosts."""
    session = requests.Session()
    host = (urlparse(OLLAMA).hostname or "").lower()
    if host in {"localhost", "127.0.0.1", "::1"}:
        session.trust_env = False
    return session


def get_db_connection() -> pg8000.dbapi.Connection:
    """Open a connection to the PostgreSQL e-commerce & vector database."""
    return pg8000.dbapi.connect(
        host=PG_HOST,
        port=PG_PORT,
        database=PG_DB,
        user=PG_USER,
        password=PG_PASSWORD,
    )


def format_vector(vec: np.ndarray | list[float]) -> str:
    """Format a 1D embedding vector as a pgvector literal string."""
    arr = np.asarray(vec, dtype=np.float32).ravel()
    return "[" + ",".join(f"{x:.7f}" for x in arr.tolist()) + "]"


def embed(texts: str | list[str]) -> np.ndarray:
    """Compute Ollama embeddings for a string or list of strings."""
    inputs = [texts] if isinstance(texts, str) else list(texts)
    if not inputs:
        return np.empty((0, EMBED_DIM), dtype=np.float32)

    with _ollama_session() as session:
        resp = session.post(
            f"{OLLAMA}/api/embed",
            json={"model": EMBED_MODEL, "input": inputs},
            timeout=120,
        )
        resp.raise_for_status()
        embeddings = resp.json()["embeddings"]
    return np.asarray(embeddings, dtype=np.float32)


def ask_llm(
    prompt: str,
    system_prompt: str | None = None,
    model: str | None = None,
    think: bool = False,
    stream_to_stdout: bool = False,
) -> str:
    """Send a streaming chat completion request to the local Ollama model."""
    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    payload: dict[str, Any] = {
        "model": model or CHAT_MODEL,
        "stream": True,
        "think": think,
        "messages": messages,
    }

    parts: list[str] = []
    with _ollama_session() as session:
        with session.post(
            f"{OLLAMA}/api/chat",
            json=payload,
            stream=True,
            timeout=(15, 300),
        ) as resp:
            resp.raise_for_status()
            for raw_line in resp.iter_lines():
                if not raw_line:
                    continue
                chunk = json.loads(raw_line)
                token = chunk.get("message", {}).get("content", "")
                if token:
                    parts.append(token)
                    if stream_to_stdout:
                        print(token, end="", flush=True)
                if chunk.get("done"):
                    break
    if stream_to_stdout:
        print()
    return "".join(parts)


def chunk_text(
    text: str,
    chunk_size: int = 550,
    chunk_overlap: int = 100,
) -> list[str]:
    """Split text into overlapping chunks preferring paragraph/sentence boundaries.

    Args:
        text: Input document text.
        chunk_size: Maximum character length per chunk.
        chunk_overlap: Character overlap preserved between consecutive chunks.
    """
    cleaned = "\n".join(line.rstrip() for line in text.strip().splitlines()).strip()
    if not cleaned:
        return []
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size")
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    length = len(cleaned)
    min_break = max(chunk_size // 2, 1)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            window = cleaned[start:end]
            split_pos = -1
            for sep in ("\n\n", "\n", ". ", "; ", ", ", " "):
                idx = window.rfind(sep, min_break)
                if idx != -1:
                    split_pos = idx + (len(sep) if sep != " " else 0)
                    break
            if split_pos > 0:
                end = start + split_pos

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= length:
            break
        start = max(end - chunk_overlap, start + 1)

    return chunks


def build_chunks(
    docs: list[SourceDocument],
    chunk_size: int = 550,
    chunk_overlap: int = 100,
) -> list[TextChunk]:
    """Convert SourceDocuments into indexed, hashed TextChunks."""
    all_chunks: list[TextChunk] = []
    for doc in docs:
        parts = chunk_text(doc.text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        total = len(parts)
        for idx, part in enumerate(parts):
            digest = hashlib.sha256(part.encode("utf-8")).hexdigest()
            meta = {
                **doc.metadata,
                "chunk_index": idx,
                "total_chunks": total,
            }
            all_chunks.append(
                TextChunk(
                    doc_key=doc.doc_key,
                    doc_type=doc.doc_type,
                    source_table=doc.source_table,
                    chunk_index=idx,
                    total_chunks=total,
                    content=part,
                    content_hash=digest,
                    metadata=meta,
                )
            )
    return all_chunks


def ensure_vector_schema(conn: pg8000.dbapi.Connection) -> None:
    """Create the pgvector extension, `rag_chunks` table, and indexes."""
    sql = VECTOR_SCHEMA_PATH.read_text(encoding="utf-8")
    statements = [stmt.strip() for stmt in sql.split(";") if stmt.strip()]
    cur = conn.cursor()
    try:
        for stmt in statements:
            cur.execute(stmt)
        conn.commit()
    finally:
        cur.close()


def _extract_schema_docs(cur: pg8000.dbapi.Cursor) -> list[SourceDocument]:
    """Extract table and view schema metadata from PostgreSQL information_schema."""
    cur.execute(
        """
        SELECT
            t.table_name,
            t.table_type,
            obj_description(c.oid, 'pg_class') AS table_comment
        FROM information_schema.tables t
        LEFT JOIN pg_class c
            ON c.relname = t.table_name
            AND c.relnamespace = 'public'::regnamespace
        WHERE t.table_schema = 'public'
          AND t.table_name <> 'rag_chunks'
        ORDER BY t.table_type, t.table_name
        """
    )
    relations = cur.fetchall()

    cur.execute(
        """
        SELECT
            table_name,
            column_name,
            data_type,
            is_nullable
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name <> 'rag_chunks'
        ORDER BY table_name, ordinal_position
        """
    )
    cols_by_table: dict[str, list[str]] = {}
    for tbl, col, dtype, nullable in cur.fetchall():
        null_tag = "NULL" if nullable == "YES" else "NOT NULL"
        cols_by_table.setdefault(tbl, []).append(f"- {col} ({dtype}, {null_tag})")

    docs: list[SourceDocument] = []
    for tbl, ttype, comment in relations:
        col_lines = "\n".join(cols_by_table.get(tbl, []))
        desc = f"Description: {comment}\n" if comment else ""
        text = (
            f"Database {ttype}: public.{tbl}\n"
            f"{desc}"
            f"Columns:\n{col_lines}"
        )
        docs.append(
            SourceDocument(
                doc_key=f"schema:{tbl}",
                doc_type="schema",
                source_table=tbl,
                text=text,
                metadata={"relation": tbl, "relation_type": ttype},
            )
        )
    return docs


def _extract_product_docs(cur: pg8000.dbapi.Cursor) -> list[SourceDocument]:
    """Extract product catalog, price history, sales totals, stock, and reviews."""
    cur.execute(
        """
        SELECT
            p.product_id,
            p.sku,
            p.name,
            cat.name AS category_name,
            p.brand,
            p.unit_cost,
            p.base_price,
            p.price_tier,
            COALESCE(SUM(vs.quantity), 0) AS total_units_sold,
            COALESCE(SUM(vs.net_item_revenue), 0) AS total_revenue,
            COALESCE(SUM(vs.gross_profit), 0) AS total_profit,
            MIN(vs.unit_price_at_sale) AS min_sale_price,
            MAX(vs.unit_price_at_sale) AS max_sale_price,
            ROUND(AVG(vs.unit_price_at_sale), 2) AS avg_sale_price
        FROM products p
        JOIN categories cat ON cat.category_id = p.category_id
        LEFT JOIN v_sales_summary vs ON vs.product_id = p.product_id
        GROUP BY p.product_id, p.sku, p.name, cat.name, p.brand,
                 p.unit_cost, p.base_price, p.price_tier
        ORDER BY p.product_id
        """
    )
    products = cur.fetchall()

    cur.execute(
        """
        SELECT product_id, unit_price, effective_from, effective_to, reason
        FROM product_price_history
        ORDER BY product_id, effective_from
        """
    )
    history_by_prod: dict[int, list[str]] = {}
    for pid, uprice, eff_from, eff_to, reason in cur.fetchall():
        end_str = eff_to.isoformat() if eff_to else "present"
        history_by_prod.setdefault(pid, []).append(
            f"  * ${uprice} ({eff_from.isoformat()} to {end_str}): {reason}"
        )

    cur.execute(
        """
        SELECT i.product_id, w.code, i.stock_on_hand
        FROM inventory i
        JOIN warehouses w ON w.warehouse_id = i.warehouse_id
        ORDER BY i.product_id, w.code
        """
    )
    stock_by_prod: dict[int, list[str]] = {}
    for pid, wh_code, qty in cur.fetchall():
        stock_by_prod.setdefault(pid, []).append(f"{wh_code}={qty}")

    cur.execute(
        """
        SELECT product_id, ROUND(AVG(rating), 2), COUNT(*)
        FROM product_reviews
        GROUP BY product_id
        """
    )
    rating_stats = {pid: (avg_r, cnt) for pid, avg_r, cnt in cur.fetchall()}

    cur.execute(
        """
        SELECT product_id, rating, review_title
        FROM (
            SELECT
                product_id,
                rating,
                review_title,
                ROW_NUMBER() OVER (PARTITION BY product_id ORDER BY reviewed_at DESC) AS rn
            FROM product_reviews
        ) ranked
        WHERE rn <= 5
        ORDER BY product_id, rn
        """
    )
    reviews_by_prod: dict[int, list[str]] = {}
    for pid, rating, title in cur.fetchall():
        reviews_by_prod.setdefault(pid, []).append(f"[{rating}/5] {title}")

    docs: list[SourceDocument] = []
    for (
        pid, sku, name, cat_name, brand, unit_cost, base_price, price_tier,
        units_sold, revenue, profit, min_p, max_p, avg_p,
    ) in products:
        avg_r, rev_cnt = rating_stats.get(pid, (None, 0))
        rating_line = f"{avg_r}/5 across {rev_cnt} reviews" if avg_r is not None else "No reviews yet"
        price_hist_block = "\n".join(history_by_prod.get(pid, ["  * Base price only"]))
        stock_line = ", ".join(stock_by_prod.get(pid, ["N/A"]))
        review_snippets = "; ".join(reviews_by_prod.get(pid, ["None"]))

        public_text = (
            f"Product: {name} (SKU: {sku}, ID: {pid})\n"
            f"Category: {cat_name} | Brand: {brand} | Price Tier: {price_tier}\n"
            f"Catalog Base Price: ${base_price}\n"
            f"Sales Performance (June-Dec 2026): {units_sold} units sold, ${revenue} net revenue.\n"
            f"Customer Rating: {rating_line}. Recent review titles: {review_snippets}."
        )
        docs.append(
            SourceDocument(
                doc_key=f"product:{sku}",
                doc_type="product",
                source_table="products",
                text=public_text,
                metadata={
                    "product_id": pid,
                    "sku": sku,
                    "product_name": name,
                    "category": cat_name,
                    "price_tier": price_tier,
                    "base_price": float(base_price),
                    "min_role": "intern",
                },
            )
        )

        ops_text = (
            f"Commercial & Operations Details for {name} (SKU: {sku}, ID: {pid})\n"
            f"Category: {cat_name} | Price Tier: {price_tier}\n"
            f"Unit Cost: ${unit_cost} | Catalog Base Price: ${base_price} | Total Gross Profit: ${profit}\n"
            f"Observed Selling Prices: min ${min_p}, avg ${avg_p}, max ${max_p}.\n"
            f"Price History:\n{price_hist_block}\n"
            f"Warehouse Inventory: {stock_line}"
        )
        docs.append(
            SourceDocument(
                doc_key=f"product_ops:{sku}",
                doc_type="product_ops",
                source_table="product_price_history",
                text=ops_text,
                metadata={
                    "product_id": pid,
                    "sku": sku,
                    "product_name": name,
                    "category": cat_name,
                    "min_role": "analyst",
                },
            )
        )
    return docs


def _extract_monthly_sales_docs(cur: pg8000.dbapi.Cursor) -> list[SourceDocument]:
    """Extract monthly revenue trend and per-month product/category breakdowns."""
    cur.execute(
        """
        SELECT
            sales_month,
            total_orders,
            unique_customers,
            net_merchandise_sales,
            gross_billed_amount,
            avg_order_value,
            mom_growth_pct
        FROM v_monthly_revenue_trend
        ORDER BY sales_month
        """
    )
    months = cur.fetchall()

    cur.execute(
        """
        SELECT
            sales_month,
            category_name,
            SUM(units_sold) AS units,
            SUM(total_revenue) AS revenue
        FROM v_monthly_product_sales
        GROUP BY sales_month, category_name
        ORDER BY sales_month, revenue DESC
        """
    )
    cats_by_month: dict[str, list[str]] = {}
    for smonth, cname, units, rev in cur.fetchall():
        cats_by_month.setdefault(smonth.isoformat(), []).append(
            f"  * {cname}: {units} units, ${rev} revenue"
        )

    cur.execute(
        """
        SELECT
            sales_month,
            sku,
            product_name,
            units_sold,
            avg_selling_price,
            total_revenue
        FROM (
            SELECT
                sales_month,
                sku,
                product_name,
                units_sold,
                avg_selling_price,
                total_revenue,
                ROW_NUMBER() OVER (PARTITION BY sales_month ORDER BY total_revenue DESC) AS rn
            FROM v_monthly_product_sales
        ) ranked
        WHERE rn <= 8
        ORDER BY sales_month, total_revenue DESC
        """
    )
    top_prods_by_month: dict[str, list[str]] = {}
    for smonth, sku, pname, units, avg_p, rev in cur.fetchall():
        top_prods_by_month.setdefault(smonth.isoformat(), []).append(
            f"  * {pname} ({sku}): {units} units at avg ${avg_p} = ${rev}"
        )

    docs: list[SourceDocument] = []
    for smonth, orders_cnt, uniq_cust, net_sales, gross_billed, aov, mom_pct in months:
        mkey = smonth.isoformat()
        mom_str = f"{mom_pct}%" if mom_pct is not None else "N/A (baseline month)"
        cat_block = "\n".join(cats_by_month.get(mkey, []))
        top_block = "\n".join(top_prods_by_month.get(mkey, []))
        text = (
            f"Monthly Sales Report for {mkey[:7]} (month starting {mkey}):\n"
            f"Completed/Shipped Orders: {orders_cnt} | Unique Customers: {uniq_cust}\n"
            f"Net Merchandise Sales: ${net_sales} | Gross Billed (with tax/shipping): ${gross_billed}\n"
            f"Average Order Value (AOV): ${aov} | Month-over-Month Growth: {mom_str}\n"
            f"Category Breakdown:\n{cat_block}\n"
            f"Top 8 Products by Revenue:\n{top_block}"
        )
        docs.append(
            SourceDocument(
                doc_key=f"monthly_sales:{mkey[:7]}",
                doc_type="monthly_sales",
                source_table="v_monthly_revenue_trend",
                text=text,
                metadata={"sales_month": mkey[:7], "total_orders": orders_cnt},
            )
        )
    return docs


def _extract_promo_and_segment_docs(cur: pg8000.dbapi.Cursor) -> list[SourceDocument]:
    """Extract promotional campaign and customer segment summaries."""
    cur.execute(
        """
        SELECT
            pr.promo_code,
            pr.campaign_name,
            pr.discount_pct,
            pr.starts_at,
            pr.ends_at,
            COUNT(o.order_id) AS orders_count,
            COALESCE(SUM(o.discount_amount), 0) AS total_discounts,
            COALESCE(SUM(o.total_amount), 0) AS total_billed
        FROM promotions pr
        LEFT JOIN orders o
            ON o.promotion_id = pr.promotion_id
            AND o.order_status IN ('completed', 'shipped')
        GROUP BY pr.promotion_id, pr.promo_code, pr.campaign_name,
                 pr.discount_pct, pr.starts_at, pr.ends_at
        ORDER BY pr.starts_at
        """
    )
    promo_lines = [
        f"  * {code} ({name}): {pct}% off from {start} to {end} -> {cnt} orders, "
        f"${disc} discounted, ${billed} billed."
        for code, name, pct, start, end, cnt, disc, billed in cur.fetchall()
    ]

    cur.execute(
        """
        SELECT
            c.segment,
            COUNT(DISTINCT c.customer_id) AS customer_count,
            COUNT(o.order_id) AS order_count,
            COALESCE(SUM(o.total_amount), 0) AS total_spend,
            ROUND(COALESCE(AVG(o.total_amount), 0), 2) AS avg_order_value
        FROM customers c
        LEFT JOIN orders o
            ON o.customer_id = c.customer_id
            AND o.order_status IN ('completed', 'shipped')
        GROUP BY c.segment
        ORDER BY total_spend DESC
        """
    )
    seg_lines = [
        f"  * {seg}: {custs} customers, {ords} completed/shipped orders, "
        f"${spend} total spend, ${aov} AOV."
        for seg, custs, ords, spend, aov in cur.fetchall()
    ]

    cur.execute(
        """
        SELECT
            c.customer_id,
            c.full_name,
            c.email,
            c.segment,
            c.city,
            c.country,
            COUNT(o.order_id) AS order_count,
            COALESCE(SUM(o.total_amount), 0) AS lifetime_spend
        FROM customers c
        JOIN orders o ON o.customer_id = c.customer_id
        WHERE o.order_status IN ('completed', 'shipped')
        GROUP BY c.customer_id, c.full_name, c.email, c.segment, c.city, c.country
        ORDER BY lifetime_spend DESC
        LIMIT 15
        """
    )
    top_cust_lines = [
        f"  * {name} ({email}) [{seg}, {city}, {country}]: {cnt} orders, ${spend} spend."
        for _, name, email, seg, city, country, cnt, spend in cur.fetchall()
    ]

    cur.execute(
        """
        SELECT
            payment_method,
            payment_status,
            COUNT(*) AS tx_count,
            COALESCE(SUM(amount_paid), 0) AS total_amount
        FROM payments
        GROUP BY payment_method, payment_status
        ORDER BY total_amount DESC
        """
    )
    payment_lines = [
        f"  * {pm} ({ps}): {cnt} transactions, ${amt} total."
        for pm, ps, cnt, amt in cur.fetchall()
    ]

    return [
        SourceDocument(
            doc_key="summary:promotions",
            doc_type="promotions",
            source_table="promotions",
            text="Promotional Campaigns Performance:\n" + "\n".join(promo_lines),
            metadata={"topic": "promotions", "min_role": "intern"},
        ),
        SourceDocument(
            doc_key="summary:customer_segments",
            doc_type="customer_segments",
            source_table="customers",
            text="Customer Segment Sales Breakdown (Aggregated):\n" + "\n".join(seg_lines),
            metadata={"topic": "customer_segments", "min_role": "analyst"},
        ),
        SourceDocument(
            doc_key="restricted:customer_pii",
            doc_type="customer_pii",
            source_table="customers",
            text="Top Customers PII & Lifetime Spend (Manager Only):\n" + "\n".join(top_cust_lines),
            metadata={"topic": "customer_pii", "min_role": "manager"},
        ),
        SourceDocument(
            doc_key="restricted:payments_summary",
            doc_type="payments",
            source_table="payments",
            text="Payment Methods & Settlement Summary (Manager Only):\n" + "\n".join(payment_lines),
            metadata={"topic": "payments", "min_role": "manager"},
        ),
    ]


def extract_database_documents(conn: pg8000.dbapi.Connection) -> list[SourceDocument]:
    """Pull structured records and analytical summaries from PostgreSQL."""
    cur = conn.cursor()
    try:
        docs: list[SourceDocument] = []
        docs.extend(_extract_schema_docs(cur))
        docs.extend(_extract_product_docs(cur))
        docs.extend(_extract_monthly_sales_docs(cur))
        docs.extend(_extract_promo_and_segment_docs(cur))
        return docs
    finally:
        cur.close()


def index_database(
    chunk_size: int = 550,
    chunk_overlap: int = 100,
    batch_size: int = 16,
    force: bool = False,
) -> dict[str, int]:
    """Extract DB documents, chunk them, embed with Ollama, and store in pgvector."""
    conn = get_db_connection()
    try:
        ensure_vector_schema(conn)
        docs = extract_database_documents(conn)
        chunks = build_chunks(docs, chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        cur = conn.cursor()
        try:
            cur.execute("SELECT doc_key, chunk_index, content_hash FROM rag_chunks")
            existing_hashes = {(dk, ci): ch for dk, ci, ch in cur.fetchall()}

            chunks_by_doc: dict[str, int] = {}
            to_upsert: list[TextChunk] = []
            for ch in chunks:
                chunks_by_doc[ch.doc_key] = max(chunks_by_doc.get(ch.doc_key, 0), ch.total_chunks)
                if force or existing_hashes.get((ch.doc_key, ch.chunk_index)) != ch.content_hash:
                    to_upsert.append(ch)

            # Remove obsolete chunks when document length shrinks or doc_keys disappear
            active_keys = list(chunks_by_doc.keys())
            if active_keys:
                cur.execute(
                    "DELETE FROM rag_chunks WHERE NOT (doc_key = ANY(%s))",
                    (active_keys,),
                )
            for doc_key, total in chunks_by_doc.items():
                cur.execute(
                    "DELETE FROM rag_chunks WHERE doc_key = %s AND chunk_index >= %s",
                    (doc_key, total),
                )

            upserted = 0
            for start in range(0, len(to_upsert), batch_size):
                batch = to_upsert[start : start + batch_size]
                vectors = embed([c.content for c in batch])
                for chunk, vec in zip(batch, vectors):
                    cur.execute(
                        """
                        INSERT INTO rag_chunks (
                            doc_key, doc_type, source_table, chunk_index, total_chunks,
                            content, content_hash, metadata, embedding, updated_at
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s::vector, NOW())
                        ON CONFLICT (doc_key, chunk_index) DO UPDATE SET
                            doc_type = EXCLUDED.doc_type,
                            source_table = EXCLUDED.source_table,
                            total_chunks = EXCLUDED.total_chunks,
                            content = EXCLUDED.content,
                            content_hash = EXCLUDED.content_hash,
                            metadata = EXCLUDED.metadata,
                            embedding = EXCLUDED.embedding,
                            updated_at = NOW()
                        """,
                        (
                            chunk.doc_key,
                            chunk.doc_type,
                            chunk.source_table,
                            chunk.chunk_index,
                            chunk.total_chunks,
                            chunk.content,
                            chunk.content_hash,
                            json.dumps(chunk.metadata),
                            format_vector(vec),
                        ),
                    )
                    upserted += 1
            conn.commit()
            return {
                "documents": len(docs),
                "total_chunks": len(chunks),
                "embedded_and_stored": upserted,
                "skipped_unchanged": len(chunks) - upserted,
            }
        finally:
            cur.close()
    finally:
        conn.close()


def search_vectors(
    query: str,
    top_k: int = 6,
    doc_type: str | None = None,
    allowed_doc_types: list[str] | None = None,
    allowed_schema_relations: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Retrieve the top-k most similar chunks from pgvector with optional RBAC filters."""
    query_vec = format_vector(embed(query)[0])
    where_clauses: list[str] = []
    params: list[Any] = [query_vec]

    if doc_type:
        where_clauses.append("doc_type = %s")
        params.append(doc_type)
    if allowed_doc_types is not None:
        if not allowed_doc_types:
            return []
        where_clauses.append("doc_type = ANY(%s)")
        params.append(list(allowed_doc_types))
    if allowed_schema_relations is not None:
        where_clauses.append("(doc_type <> 'schema' OR source_table = ANY(%s))")
        params.append(list(allowed_schema_relations))

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    params.extend([query_vec, top_k])

    sql = f"""
        SELECT
            doc_key,
            doc_type,
            source_table,
            chunk_index,
            content,
            metadata,
            ROUND((1 - (embedding <=> %s::vector))::numeric, 4) AS similarity
        FROM rag_chunks
        {where_sql}
        ORDER BY embedding <=> %s::vector
        LIMIT %s
    """

    conn = get_db_connection()
    try:
        cur = conn.cursor()
        try:
            cur.execute(sql, tuple(params))
            rows = cur.fetchall()
            return [
                {
                    "doc_key": dk,
                    "doc_type": dt,
                    "source_table": st,
                    "chunk_index": ci,
                    "content": content,
                    "metadata": meta,
                    "similarity": float(sim),
                }
                for dk, dt, st, ci, content, meta, sim in rows
            ]
        finally:
            cur.close()
    finally:
        conn.close()


def get_vector_store_stats() -> list[tuple[str, int]]:
    """Return stored chunk counts grouped by doc_type from pgvector."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        try:
            cur.execute(
                """
                SELECT doc_type, COUNT(*)
                FROM rag_chunks
                GROUP BY doc_type
                ORDER BY COUNT(*) DESC, doc_type
                """
            )
            return [(dt, int(cnt)) for dt, cnt in cur.fetchall()]
        finally:
            cur.close()
    finally:
        conn.close()


def answer_question(
    question: str,
    top_k: int = 6,
    doc_type: str | None = None,
    model: str | None = None,
    think: bool = False,
    stream_to_stdout: bool = False,
    allowed_doc_types: list[str] | None = None,
    allowed_schema_relations: list[str] | None = None,
    role_label: str | None = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Answer a natural language question grounded in retrieved pgvector chunks."""
    hits = search_vectors(
        question,
        top_k=top_k,
        doc_type=doc_type,
        allowed_doc_types=allowed_doc_types,
        allowed_schema_relations=allowed_schema_relations,
    )
    if not hits:
        return (
            "No matching authorized chunks found in `rag_chunks`.",
            [],
        )

    context_blocks = []
    for idx, hit in enumerate(hits, start=1):
        context_blocks.append(
            f"[Source {idx} | {hit['doc_key']} (chunk {hit['chunk_index']}, "
            f"similarity={hit['similarity']:.4f})]\n{hit['content']}"
        )
    context_str = "\n\n---\n\n".join(context_blocks)

    role_note = f" The caller's authorized role is '{role_label}'." if role_label else ""
    system_prompt = (
        "You are an enterprise e-commerce database assistant. Answer using ONLY the "
        "retrieved PostgreSQL context below. Cite exact figures, SKUs, dates, and "
        "table/document keys when relevant. Do not extrapolate restricted data or "
        "details absent from the context."
        f"{role_note}"
    )
    prompt = f"Context from PostgreSQL Vector Store:\n{context_str}\n\nQuestion: {question}"
    answer = ask_llm(
        prompt,
        system_prompt=system_prompt,
        model=model,
        think=think,
        stream_to_stdout=stream_to_stdout,
    )
    return answer, hits


def main() -> None:
    parser = argparse.ArgumentParser(description="PostgreSQL + pgvector RAG pipeline")
    parser.add_argument("--index", action="store_true", help="Extract, chunk, embed, and store DB data in pgvector")
    parser.add_argument("--force", action="store_true", help="Re-embed all chunks even if unchanged")
    parser.add_argument("--chunk-size", type=int, default=550, help="Max characters per chunk")
    parser.add_argument("--chunk-overlap", type=int, default=100, help="Overlap characters between chunks")
    parser.add_argument("--stats", action="store_true", help="Show vector count by doc_type")
    parser.add_argument("--search", type=str, help="Run semantic vector search only")
    parser.add_argument("--ask", type=str, help="Retrieve context and ask the LLM")
    parser.add_argument("--role", type=str, default=None, help="Optional RBAC role: intern, analyst, manager")
    parser.add_argument("--doc-type", type=str, default=None, help="Optional filter: schema, product, product_ops, monthly_sales, promotions, customer_segments, customer_pii, payments")
    parser.add_argument("--top-k", type=int, default=6, help="Number of chunks to retrieve")
    parser.add_argument("--model", type=str, default=None, help="Override Ollama chat model (e.g. gemma4:12b or gemma4:e4b)")
    parser.add_argument("--think", action="store_true", help="Enable model chain-of-thought thinking (slower on CPU)")
    args = parser.parse_args()

    if not any([args.index, args.stats, args.search, args.ask]):
        parser.print_help()
        return

    if args.index:
        summary = index_database(
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
            force=args.force,
        )
        print("Indexing complete:", json.dumps(summary, indent=2))

    if args.stats:
        stats = get_vector_store_stats()
        print("pgvector `rag_chunks` counts:")
        for dt, cnt in stats:
            print(f"  - {dt}: {cnt}")

    if args.search:
        if args.role:
            import pep

            res = pep.enforce_rag_search(args.role, args.search, top_k=args.top_k, doc_type=args.doc_type)
            print(f"PEP Decision: {res['decision']} (audit_id={res['audit_id']}) - {res['reason']}")
            results = res["hits"]
        else:
            results = search_vectors(args.search, top_k=args.top_k, doc_type=args.doc_type)
        for i, r in enumerate(results, start=1):
            print(f"\n[{i}] {r['doc_key']} (chunk {r['chunk_index']}, sim={r['similarity']:.4f})")
            print(r["content"])

    if args.ask:
        if args.role:
            import pep

            res = pep.enforce_rag_ask(
                args.role,
                args.ask,
                top_k=args.top_k,
                doc_type=args.doc_type,
                model=args.model,
                think=args.think,
            )
            print(f"\nPEP Decision: {res['decision']} (audit_id={res['audit_id']}) - {res['reason']}")
            print("\n=== Answer ===")
            print(res["answer"])
            hits = res["hits"]
        else:
            print("\n=== Answer ===")
            _, hits = answer_question(
                args.ask,
                top_k=args.top_k,
                doc_type=args.doc_type,
                model=args.model,
                think=args.think,
                stream_to_stdout=True,
            )
        print("\n=== Sources ===")
        for h in hits:
            print(f"  - {h['doc_key']} [chunk {h['chunk_index']}, sim={h['similarity']:.4f}]")


if __name__ == "__main__":
    main()
