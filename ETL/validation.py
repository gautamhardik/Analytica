"""Data-quality checks. Everything except the last check runs before the database is touched."""

import polars as pl
from sqlalchemy import Connection, text

from ETL.config import get_logger
from ETL.exceptions import ValidationError

logger = get_logger("Validation")

NATURAL_KEYS = {
    "dim_geography": ["zip_code_prefix"],
    "dim_customer": ["customer_id"],
    "dim_seller": ["seller_id"],
    "dim_product": ["product_id"],
    "dim_date": ["date_key"],
    "fact_sales": ["order_id", "order_item_id"],
}
FACT_KEYS = ["customer_key", "seller_key", "product_key", "purchase_date_key"]


def validate_row_counts(df: pl.DataFrame, expected: int, name: str) -> None:
    if df.height != expected:
        raise ValidationError(f"{name}: expected {expected:,} rows, got {df.height:,}")


def validate_grain_uniqueness(df: pl.DataFrame, grain: list[str], name: str) -> None:
    duplicates = df.height - df.select(grain).n_unique()
    if duplicates:
        raise ValidationError(f"{name}: {duplicates:,} duplicate rows on {grain}")


def validate_null_keys(df: pl.DataFrame, columns: list[str], name: str, allow_orphans: bool = False) -> int:
    """Return the number of nulls in the key columns; raise unless orphans are allowed."""
    total = 0
    for column in columns:
        nulls = df[column].null_count()
        total += nulls
        if nulls and not allow_orphans:
            raise ValidationError(f"{name}: {nulls:,} rows have no '{column}'")
        if nulls:
            logger.warning("%s: %s rows have no '%s'", name, f"{nulls:,}", column)
    return total


def validate_business_rules(df: pl.DataFrame) -> None:
    for column in ("price", "freight_value", "total_sales_amount"):
        bad = df.filter(pl.col(column).is_null() | pl.col(column).is_nan() | (pl.col(column) < 0)).height
        if bad:
            raise ValidationError(f"fact_sales: {bad:,} rows have a negative or missing '{column}'")
    if df.filter(pl.col("quantity") <= 0).height:
        raise ValidationError("fact_sales: quantity must be positive")


def validate_revenue_reconciliation(order_items: pl.DataFrame, fact: pl.DataFrame) -> None:
    """Item and freight totals in the fact table must equal the raw file to the cent."""
    for column in ("price", "freight_value"):
        raw, loaded = float(order_items[column].sum()), float(fact[column].sum())
        if abs(raw - loaded) > 0.01:
            raise ValidationError(f"Revenue reconciliation failed for {column}: raw {raw:,.2f}, fact {loaded:,.2f}")


def validate_warehouse(tables: dict[str, pl.DataFrame], sources: dict[str, pl.DataFrame]) -> dict[str, int]:
    """Run every in-memory check. Returns the warning count per table."""
    warnings = dict.fromkeys(tables, 0)
    for name, grain in NATURAL_KEYS.items():
        validate_grain_uniqueness(tables[name], grain, name)
    for name, source in (("dim_customer", "customers"), ("dim_seller", "sellers"),
                         ("dim_product", "products"), ("fact_sales", "order_items")):
        validate_row_counts(tables[name], sources[source].height, name)
    # Some zip prefixes and category names have no lookup row in the Olist files.
    for name, column in (("dim_customer", "geography_key"), ("dim_seller", "geography_key"),
                         ("dim_product", "product_category_name_english")):
        warnings[name] = validate_null_keys(tables[name], [column], name, allow_orphans=True)
    validate_null_keys(tables["fact_sales"], FACT_KEYS, "fact_sales")
    validate_business_rules(tables["fact_sales"])
    validate_revenue_reconciliation(sources["order_items"], tables["fact_sales"])
    logger.info("All in-memory checks passed")
    return warnings


def validate_loaded_counts(conn: Connection, tables: dict[str, pl.DataFrame]) -> None:
    """Inside the load transaction: every table must hold exactly the rows that were built."""
    for name, df in tables.items():
        count = conn.execute(text(f"SELECT COUNT(*) FROM {name}")).scalar_one()
        if count != df.height:
            raise ValidationError(f"{name}: {count:,} rows in the database, expected {df.height:,}")
