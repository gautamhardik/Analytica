"""Derived tables: everything the API reads that is computed from the star schema.

They are rebuilt from ``fact_sales`` whenever its contents change (first start, or after an
ETL run), and the ML personas are reloaded whenever the shipped assignments file changes.
A rebuild is one transaction that writes ``*__new`` tables and swaps them in at the end, so
readers never see a missing or half-filled table and a crash leaves the old ones in place. An
advisory lock keeps concurrent workers from rebuilding at the same time.

Customer segments are defined here, per customer over their whole history:
  vip     lifetime spend of at least R$ 1,000
  repeat  two or more orders (and not vip)
  new     exactly one order (and not vip)
"""

import asyncio
import csv
import gzip
import hashlib
import logging
from pathlib import Path

from sqlalchemy import NullPool, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.cache import cache
from app.core.config import settings
from app.core.database import engine, make_engine

logger = logging.getLogger("analytica")

WAREHOUSE_ERRORS = (SQLAlchemyError, OSError, TimeoutError, RuntimeError)

VIP_MIN_SPEND = 1000
# Bump when any SQL below changes, so existing deployments rebuild.
LOGIC_VERSION = "5"
LOCK_ID = 7_246_133_901  # any number no other program locks
SEGMENT_ASSIGNMENTS = Path(__file__).resolve().parents[1] / "ml" / "segmentation" / "assignments.csv.gz"

# (table, SELECT, [primary key, other indexes...]). {new:x} becomes the freshly built version of x.
DERIVED_TABLES: list[tuple[str, str, list[str]]] = [
    (
        "reporting_filter_customer_orders",
        f"""
        SELECT c.customer_unique_id,
               SUM(f.total_sales_amount) AS lifetime_revenue,
               COUNT(DISTINCT f.order_id) AS order_count,
               CAST(SUM(f.quantity) AS BIGINT) AS total_items,
               MAX(d.full_date) AS last_order_date,
               CASE WHEN SUM(f.total_sales_amount) >= {VIP_MIN_SPEND} THEN 'vip'
                    WHEN COUNT(DISTINCT f.order_id) > 1 THEN 'repeat'
                    ELSE 'new' END AS segment
        FROM fact_sales f
        JOIN dim_customer c ON c.customer_key = f.customer_key
        JOIN dim_date d ON d.date_key = f.purchase_date_key
        GROUP BY c.customer_unique_id
        """,
        ["PRIMARY KEY (customer_unique_id)", "(segment)", "(last_order_date)"],
    ),
    (
        "fact_sales_denormalized",
        """
        SELECT f.sales_key, f.order_id, f.quantity, f.price, f.freight_value, f.total_sales_amount,
               c.customer_unique_id, r.segment,
               COALESCE(g.state_code, 'unknown') AS state_code,
               COALESCE(p.product_category_name_english, 'uncategorized') AS product_category_name_english,
               s.seller_id,
               COALESCE(gs.city_name, 'unknown') AS seller_city,
               COALESCE(gs.state_code, 'unknown') AS seller_state,
               d.full_date AS order_date, d.month_year, d.year_number, d.month_number
        FROM fact_sales f
        JOIN dim_customer c ON c.customer_key = f.customer_key
        JOIN {new:reporting_filter_customer_orders} r ON r.customer_unique_id = c.customer_unique_id
        JOIN dim_product p ON p.product_key = f.product_key
        JOIN dim_seller s ON s.seller_key = f.seller_key
        JOIN dim_date d ON d.date_key = f.purchase_date_key
        LEFT JOIN dim_geography g ON g.geography_key = c.geography_key
        LEFT JOIN dim_geography gs ON gs.geography_key = s.geography_key
        """,
        [
            "PRIMARY KEY (sales_key)", "(order_id)", "(month_year, state_code)",
            "(state_code)", "(product_category_name_english, month_year)",
            "(segment)", "(seller_id)", "(customer_unique_id)",
        ],
    ),
    (
        "rpt_exec_orders",
        """
        SELECT order_id, MAX(customer_unique_id) AS customer_unique_id, MAX(segment) AS segment,
               MAX(state_code) AS state_code, MAX(order_date) AS order_date, MAX(month_year) AS month_year,
               SUM(total_sales_amount) AS revenue, CAST(SUM(quantity) AS BIGINT) AS quantity,
               SUM(freight_value) AS freight
        FROM {new:fact_sales_denormalized}
        GROUP BY order_id
        """,
        [
            "PRIMARY KEY (order_id)", "(month_year, state_code)", "(state_code)",
            "(segment)", "(customer_unique_id)",
        ],
    ),
    (
        "reporting_sales_summary",
        """
        SELECT year_number, month_number, month_year AS order_month,
               SUM(total_sales_amount) AS total_revenue,
               COUNT(DISTINCT order_id) AS total_orders,
               COUNT(DISTINCT customer_unique_id) AS total_customers,
               ROUND(SUM(total_sales_amount) / COUNT(DISTINCT order_id), 2) AS average_order_value
        FROM {new:fact_sales_denormalized}
        GROUP BY year_number, month_number, month_year
        """,
        ["PRIMARY KEY (order_month)"],
    ),
    (
        "reporting_category_summary",
        """
        SELECT product_category_name_english AS product_category,
               SUM(total_sales_amount) AS total_revenue,
               COUNT(DISTINCT order_id) AS total_orders,
               CAST(SUM(quantity) AS BIGINT) AS total_items_sold,
               ROUND(SUM(price) / SUM(quantity), 2) AS average_item_price
        FROM {new:fact_sales_denormalized}
        GROUP BY product_category_name_english
        """,
        ["PRIMARY KEY (product_category)"],
    ),
    (
        "reporting_state_summary",
        """
        SELECT state_code,
               SUM(total_sales_amount) AS total_revenue,
               COUNT(DISTINCT order_id) AS total_orders,
               COUNT(DISTINCT customer_unique_id) AS total_customers,
               SUM(freight_value) AS total_freight_cost
        FROM {new:fact_sales_denormalized}
        GROUP BY state_code
        """,
        ["PRIMARY KEY (state_code)"],
    ),
    (
        "reporting_customer_summary",
        """
        SELECT customer_unique_id, segment, lifetime_revenue, order_count AS total_orders,
               total_items AS total_items_purchased,
               ROUND(lifetime_revenue / order_count, 2) AS average_order_value,
               order_count > 1 AS is_repeat_customer, last_order_date
        FROM {new:reporting_filter_customer_orders}
        """,
        ["PRIMARY KEY (customer_unique_id)", "(lifetime_revenue)"],
    ),
    (
        "reporting_seller_summary",
        """
        SELECT seller_id, MAX(seller_state) AS seller_state, MAX(seller_city) AS seller_city,
               COUNT(DISTINCT order_id) AS orders_fulfilled,
               CAST(SUM(quantity) AS BIGINT) AS items_sold,
               SUM(total_sales_amount) AS total_revenue_generated
        FROM {new:fact_sales_denormalized}
        GROUP BY seller_id
        """,
        ["PRIMARY KEY (seller_id)", "(total_revenue_generated)"],
    ),
]


def _new(table: str) -> str:
    return f"{table}__new"


def _resolve(sql: str) -> str:
    for table, _, _ in DERIVED_TABLES:
        sql = sql.replace(f"{{new:{table}}}", _new(table))
    return sql


async def _fingerprint(conn: AsyncConnection) -> str:
    """Changes whenever fact_sales is reloaded or edited, or the derived SQL changes."""
    row = (await conn.execute(text(
        "SELECT COUNT(*), MAX(sales_key), MAX(etl_updated_at), SUM(total_sales_amount) FROM fact_sales"
    ))).one()
    return hashlib.sha256("|".join([LOGIC_VERSION, *map(str, row)]).encode()).hexdigest()[:16]


# Rows of warehouse_state: what the derived tables and the persona table were last built from.
DERIVED, PERSONAS = 1, 2


async def _stored_state(conn: AsyncConnection) -> dict[int, str]:
    if not (await conn.execute(text("SELECT to_regclass('warehouse_state') IS NOT NULL"))).scalar():
        return {}
    return {row.id: row.fingerprint for row in await conn.execute(text("SELECT id, fingerprint FROM warehouse_state"))}


async def _store_state(conn: AsyncConnection, id_: int, fingerprint: str) -> None:
    await conn.execute(text(
        "CREATE TABLE IF NOT EXISTS warehouse_state ("
        " id SMALLINT PRIMARY KEY, fingerprint VARCHAR(64) NOT NULL, refreshed_at TIMESTAMPTZ NOT NULL)"
    ))
    await conn.execute(
        text("INSERT INTO warehouse_state (id, fingerprint, refreshed_at) VALUES (:i, :f, now())"
             " ON CONFLICT (id) DO UPDATE SET fingerprint = excluded.fingerprint, refreshed_at = now()"),
        {"i": id_, "f": fingerprint},
    )


async def _rebuild(conn: AsyncConnection, fingerprint: str) -> None:
    for table, select, indexes in DERIVED_TABLES:
        new = _new(table)
        await conn.execute(text(f"DROP TABLE IF EXISTS {new}"))
        await conn.execute(text(f"CREATE TABLE {new} AS {_resolve(select)}"))
        await conn.execute(text(f"ALTER TABLE {new} ADD {indexes[0]}"))
        for columns in indexes[1:]:
            await conn.execute(text(f"CREATE INDEX ON {new} {columns}"))
        await conn.execute(text(f"ANALYZE {new}"))
    # The swap waits for running queries, and new queries wait for the swap: give up rather than
    # block the API behind one slow download. The next check tries again.
    await conn.execute(text("SET LOCAL lock_timeout = '30s'"))
    for table, _, _ in DERIVED_TABLES:
        await conn.execute(text(f"DROP TABLE IF EXISTS {table}"))
        await conn.execute(text(f"ALTER TABLE {_new(table)} RENAME TO {table}"))
    await _store_state(conn, DERIVED, fingerprint)


def _read_personas() -> list[dict[str, str | int | float]]:
    with gzip.open(SEGMENT_ASSIGNMENTS, "rt", encoding="utf-8", newline="") as f:
        return [
            {**row, "cluster_id": int(row["cluster_id"]), "confidence_score": float(row["confidence_score"])}
            for row in csv.DictReader(f)
        ]


async def _load_ml_segments(conn: AsyncConnection, fingerprint: str) -> None:
    """Load the persona per customer that ships with the segmentation model."""
    rows = await asyncio.to_thread(_read_personas)
    await conn.execute(text(
        "CREATE TABLE IF NOT EXISTS customer_segment_ml ("
        " customer_unique_id VARCHAR(50) PRIMARY KEY, cluster_id INTEGER NOT NULL, persona VARCHAR(50) NOT NULL,"
        " confidence_score DOUBLE PRECISION, model_version VARCHAR(20))"
    ))
    await conn.execute(text("DELETE FROM customer_segment_ml"))
    insert = text(
        "INSERT INTO customer_segment_ml (customer_unique_id, cluster_id, persona, confidence_score, model_version)"
        " VALUES (:customer_unique_id, :cluster_id, :persona, :confidence_score, :model_version)"
    )
    for start in range(0, len(rows), 5000):
        await conn.execute(insert, rows[start:start + 5000])
    await _store_state(conn, PERSONAS, fingerprint)
    logger.info("Loaded %s persona assignments", f"{len(rows):,}")


async def refresh_if_changed() -> bool:
    """Bring the derived tables and personas up to date. Returns True when something was rebuilt."""
    if settings.warehouse_read_only:
        await _adopt_current_state()
        return False
    personas = hashlib.sha256(await asyncio.to_thread(SEGMENT_ASSIGNMENTS.read_bytes)).hexdigest()[:16]
    async with engine.connect() as conn:
        wanted = {DERIVED: await _fingerprint(conn), PERSONAS: personas}
        changed = await _stored_state(conn) != wanted
    rebuilt = changed and await _refresh(wanted)
    cache.namespace = "-".join(wanted.values())
    return rebuilt


async def _adopt_current_state() -> None:
    async with engine.connect() as conn:
        stored = await _stored_state(conn)
    if set(stored) != {DERIVED, PERSONAS}:
        raise RuntimeError('The warehouse is not prepared. Run "python -m app.cli refresh" as the database owner.')
    cache.namespace = f"{stored[DERIVED]}-{stored[PERSONAS]}"


async def _refresh(wanted: dict[int, str]) -> bool:
    # Its own connection, because a rebuild may take longer than any API query is allowed to.
    maintenance = make_engine(query_timeout=None, poolclass=NullPool)
    try:
        async with maintenance.begin() as conn:
            await conn.execute(text("SET LOCAL lock_timeout = '300s'"))
            await conn.execute(text(f"SELECT pg_advisory_xact_lock({LOCK_ID})"))
            # Another worker may have finished while this one waited.
            stored = await _stored_state(conn)
            if stored.get(DERIVED) != wanted[DERIVED]:
                logger.info("Warehouse changed, rebuilding derived tables")
                await _rebuild(conn, wanted[DERIVED])
            if stored.get(PERSONAS) != wanted[PERSONAS]:
                await _load_ml_segments(conn, wanted[PERSONAS])
            return stored != wanted
    finally:
        await maintenance.dispose()


async def watch_warehouse() -> None:
    """Background task: pick up ETL runs without a restart, and recover if the database starts late."""
    while True:
        await asyncio.sleep(settings.warehouse_check_seconds if cache.namespace != "init" else 5)
        try:
            await refresh_if_changed()
        except WAREHOUSE_ERRORS:
            logger.exception("Warehouse check failed")
