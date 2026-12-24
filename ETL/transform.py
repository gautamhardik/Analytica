"""Transformation: pure functions from raw DataFrames to warehouse tables.

Surrogate keys are assigned here, in natural-key order, so the whole warehouse can be
built and validated in memory before the database is touched.
"""

import polars as pl

from ETL.config import get_logger
from ETL.exceptions import TransformationError

logger = get_logger("Transform")

TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"


def _with_surrogate_key(df: pl.DataFrame, natural_key: str, key_name: str) -> pl.DataFrame:
    return df.sort(natural_key).with_row_index(key_name, offset=1).with_columns(pl.col(key_name).cast(pl.Int32))


def _parse_timestamp(column: str) -> pl.Expr:
    return pl.col(column).str.strptime(pl.Datetime, TIMESTAMP_FORMAT, strict=False)


def transform_geography(geolocation: pl.DataFrame) -> pl.DataFrame:
    """One row per zip prefix: most common city/state and the median coordinate.

    The raw file holds many points per prefix, some far outside Brazil, so the median
    is used instead of the mean. Ties are broken alphabetically to keep runs repeatable.
    """
    raw = geolocation.rename({
        "geolocation_zip_code_prefix": "zip_code_prefix",
        "geolocation_city": "city_name",
        "geolocation_state": "state_code",
        "geolocation_lat": "latitude",
        "geolocation_lng": "longitude",
    })
    place = (
        raw.group_by("zip_code_prefix", "city_name", "state_code")
        .len()
        .sort(["zip_code_prefix", "len", "city_name", "state_code"], descending=[False, True, False, False])
        .unique("zip_code_prefix", keep="first", maintain_order=True)
        .drop("len")
    )
    coords = raw.group_by("zip_code_prefix").agg(pl.col("latitude").median(), pl.col("longitude").median())
    return _with_surrogate_key(place.join(coords, on="zip_code_prefix"), "zip_code_prefix", "geography_key")


def transform_customer(customers: pl.DataFrame, dim_geography: pl.DataFrame) -> pl.DataFrame:
    """One row per customer_id (Olist issues a new customer_id per order)."""
    joined = customers.join(
        dim_geography.select("zip_code_prefix", "geography_key"),
        left_on="customer_zip_code_prefix", right_on="zip_code_prefix", how="left",
    )
    return _with_surrogate_key(
        joined.select("customer_id", "customer_unique_id", "geography_key"), "customer_id", "customer_key"
    )


def transform_seller(sellers: pl.DataFrame, dim_geography: pl.DataFrame) -> pl.DataFrame:
    """One row per seller_id."""
    joined = sellers.join(
        dim_geography.select("zip_code_prefix", "geography_key"),
        left_on="seller_zip_code_prefix", right_on="zip_code_prefix", how="left",
    )
    return _with_surrogate_key(joined.select("seller_id", "geography_key"), "seller_id", "seller_key")


def transform_product(products: pl.DataFrame, categories: pl.DataFrame) -> pl.DataFrame:
    """One row per product_id, with the English category name and the volume in cm3."""
    joined = products.join(categories, on="product_category_name", how="left").with_columns(
        (pl.col("product_length_cm") * pl.col("product_height_cm") * pl.col("product_width_cm"))
        .alias("product_volume_cm3")
    )
    return _with_surrogate_key(
        joined.select(
            "product_id", "product_category_name", "product_category_name_english",
            pl.col("product_name_lenght").alias("product_name_length"),
            pl.col("product_description_lenght").alias("product_description_length"),
            "product_photos_qty", "product_weight_g", "product_length_cm", "product_height_cm",
            "product_width_cm", "product_volume_cm3",
        ),
        "product_id", "product_key",
    )


def transform_date(orders: pl.DataFrame) -> pl.DataFrame:
    """Continuous calendar from the first purchase to the last estimated delivery."""
    bounds = orders.select(
        _parse_timestamp("order_purchase_timestamp").min().alias("start"),
        _parse_timestamp("order_estimated_delivery_date").max().alias("end"),
    ).row(0)
    if bounds[0] is None or bounds[1] is None:
        raise TransformationError("Order timestamps could not be parsed; the date dimension has no range.")

    d = pl.col("full_date")
    return pl.DataFrame({
        "full_date": pl.date_range(bounds[0].date(), bounds[1].date(), "1d", eager=True)
    }).select(
        d.dt.strftime("%Y%m%d").cast(pl.Int32).alias("date_key"),
        d,
        d.dt.day().alias("day_number"),
        d.dt.strftime("%A").alias("day_name"),
        d.dt.week().alias("week_number"),
        d.dt.month().alias("month_number"),
        d.dt.strftime("%B").alias("month_name"),
        d.dt.strftime("%b").alias("month_short_name"),
        d.dt.strftime("%Y-%m").alias("month_year"),
        d.dt.quarter().alias("quarter_number"),
        ("Q" + d.dt.quarter().cast(pl.String)).alias("quarter_name"),
        (d.dt.year().cast(pl.String) + "Q" + d.dt.quarter().cast(pl.String)).alias("quarter_label"),
        d.dt.year().alias("year_number"),
        d.dt.ordinal_day().alias("day_of_year"),
        (d.dt.weekday() >= 6).alias("is_weekend"),
        (d.dt.day() == 1).alias("is_month_start"),
        (d == d.dt.month_end()).alias("is_month_end"),
    )


def transform_fact_sales(
    order_items: pl.DataFrame,
    orders: pl.DataFrame,
    dim_customer: pl.DataFrame,
    dim_seller: pl.DataFrame,
    dim_product: pl.DataFrame,
    dim_date: pl.DataFrame,
) -> pl.DataFrame:
    """One row per order item. Olist lists each unit on its own row, so quantity is 1."""
    purchase_key = _parse_timestamp("order_purchase_timestamp").dt.strftime("%Y%m%d").cast(pl.Int32)
    known_dates = dim_date.select(pl.col("date_key").alias("purchase_date_key"))
    return (
        order_items
        .join(
            orders.select("order_id", "customer_id", purchase_key.alias("purchase_date_key")),
            on="order_id", how="inner",
        )
        .join(known_dates.with_columns(pl.lit(True).alias("_known")), on="purchase_date_key", how="left")
        .with_columns(pl.when(pl.col("_known")).then("purchase_date_key").alias("purchase_date_key"))
        .join(dim_customer.select("customer_id", "customer_key"), on="customer_id", how="left")
        .join(dim_seller.select("seller_id", "seller_key"), on="seller_id", how="left")
        .join(dim_product.select("product_id", "product_key"), on="product_id", how="left")
        .select(
            "order_id",
            pl.col("order_item_id").cast(pl.Int32),
            "customer_key", "product_key", "seller_key", "purchase_date_key",
            pl.lit(1).cast(pl.Int32).alias("quantity"),
            pl.col("price").cast(pl.Float64).round(2),
            pl.col("freight_value").cast(pl.Float64).round(2),
            (pl.col("price") + pl.col("freight_value")).round(2).alias("total_sales_amount"),
        )
        .sort("order_id", "order_item_id")
    )


def build_warehouse(sources: dict[str, pl.DataFrame]) -> dict[str, pl.DataFrame]:
    """Build every warehouse table, keyed by table name, in load order."""
    try:
        geography = transform_geography(sources["geolocation"])
        customer = transform_customer(sources["customers"], geography)
        seller = transform_seller(sources["sellers"], geography)
        product = transform_product(sources["products"], sources["categories"])
        date = transform_date(sources["orders"])
        fact = transform_fact_sales(sources["order_items"], sources["orders"], customer, seller, product, date)
    except TransformationError:
        raise
    except Exception as e:
        raise TransformationError(f"Building the warehouse tables failed: {e}") from e
    tables = {
        "dim_geography": geography, "dim_customer": customer, "dim_seller": seller,
        "dim_product": product, "dim_date": date, "fact_sales": fact,
    }
    for name, df in tables.items():
        logger.info("Built %s: %s rows", name, f"{df.height:,}")
    return tables
