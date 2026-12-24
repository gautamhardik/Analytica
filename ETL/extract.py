"""Extraction: read the raw Olist CSV files into Polars DataFrames."""

from pathlib import Path

import polars as pl

from ETL.config import RAW_DATA_DIR, get_logger
from ETL.exceptions import ExtractionError

logger = get_logger("Extract")

# Only the sources the warehouse actually loads, with the columns it needs.
SOURCES: dict[str, tuple[str, list[str]]] = {
    "orders": (
        "olist_orders_dataset.csv",
        ["order_id", "customer_id", "order_purchase_timestamp", "order_estimated_delivery_date"],
    ),
    "order_items": (
        "olist_order_items_dataset.csv",
        ["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"],
    ),
    "customers": (
        "olist_customers_dataset.csv",
        ["customer_id", "customer_unique_id", "customer_zip_code_prefix"],
    ),
    "products": (
        "olist_products_dataset.csv",
        [
            "product_id", "product_category_name", "product_name_lenght", "product_description_lenght",
            "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm", "product_width_cm",
        ],
    ),
    "sellers": ("olist_sellers_dataset.csv", ["seller_id", "seller_zip_code_prefix"]),
    "geolocation": (
        "olist_geolocation_dataset.csv",
        [
            "geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
            "geolocation_city", "geolocation_state",
        ],
    ),
    "categories": (
        "product_category_name_translation.csv",
        ["product_category_name", "product_category_name_english"],
    ),
}


def load_source(name: str, raw_dir: Path | None = None) -> pl.DataFrame:
    """Read one source file, checking that the expected columns are present."""
    filename, columns = SOURCES[name]
    path = (raw_dir or RAW_DATA_DIR) / filename
    if not path.is_file():
        raise ExtractionError(f"Source file for '{name}' not found: {path}")
    try:
        df = pl.read_csv(path, columns=columns)
    except Exception as e:
        raise ExtractionError(f"Failed to read '{name}' from {path}: {e}") from e
    if df.is_empty():
        raise ExtractionError(f"Source file for '{name}' has no rows: {path}")
    logger.info("Extracted %s: %s rows", name, f"{df.height:,}")
    return df


def load_all_sources(raw_dir: Path | None = None) -> dict[str, pl.DataFrame]:
    """Read every source. All missing files are reported at once."""
    directory = raw_dir or RAW_DATA_DIR
    missing = [filename for filename, _ in SOURCES.values() if not (directory / filename).is_file()]
    if missing:
        raise ExtractionError(
            f"Missing source files in {directory}: {', '.join(missing)}. "
            "Download them from https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce"
        )
    return {name: load_source(name, directory) for name in SOURCES}
