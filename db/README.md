# E-Commerce PostgreSQL Database

Structured PostgreSQL schema and deterministic seed dataset covering **7 calendar months** (`2026-06-01` through `2026-12-08`) with **24 products** across **6 categories** and **4 price tiers** (`budget`, `mid_range`, `premium`, `luxury`).

## Files

- `schema.sql` — Tables, constraints, foreign keys, indexes, column comments, and analytical views (`v_sales_summary`, `v_monthly_product_sales`, `v_monthly_revenue_trend`).
- `seed.sql` — Pre-generated SQL dataset: 6 categories, 24 products, catalog price history, 4 warehouses, 96 inventory rows, 5 promotional campaigns, 160 customers, 2,379 orders, 4,493 order line items, 2,379 payments, and 936 product reviews.
- `generate_seed.py` — Deterministic Python generator (`SEED = 20261209`, stdlib only) that regenerates `seed.sql`.
- `sample_queries.sql` — Ready-to-run analytical SQL queries (monthly trends, product revenue across price tiers, category shares, promo impact, top customers).

## Running in Docker (Recommended)

Start the PostgreSQL container (automatically initializes `ecommerce_db` with `schema.sql` and `seed.sql` on first boot):

```powershell
docker compose up -d --wait
```

Connect with `psql` inside the container:

```powershell
docker exec -it ecommerce-postgres psql -U postgres -d ecommerce_db
```

## Loading into Local PostgreSQL

1. Ensure your PostgreSQL server is running on port `5432` (for PostgreSQL 18 installed at `C:\Program Files\PostgreSQL\18`).
2. Create the database and load `schema.sql` and `seed.sql`:

```powershell
$psql = "C:\Program Files\PostgreSQL\18\bin\psql.exe"

& $psql -h localhost -U postgres -c "CREATE DATABASE ecommerce_db;"
& $psql -h localhost -U postgres -d ecommerce_db -v ON_ERROR_STOP=1 -f db/schema.sql
& $psql -h localhost -U postgres -d ecommerce_db -v ON_ERROR_STOP=1 -f db/seed.sql
```

3. Run the verification / analytics queries:

```powershell
& $psql -h localhost -U postgres -d ecommerce_db -f db/sample_queries.sql
```

## Regenerating the Seed Data (Optional)

```powershell
.\.venv\Scripts\python.exe db\generate_seed.py
```
