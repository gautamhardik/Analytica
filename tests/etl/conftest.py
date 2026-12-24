"""A tiny, hand-checkable copy of the Olist source files."""

import polars as pl
import pytest

from ETL.extract import SOURCES


def _orders() -> pl.DataFrame:
    return pl.DataFrame({
        "order_id": ["o1", "o2", "o3"],
        "customer_id": ["c1", "c2", "c3"],
        "order_purchase_timestamp": ["2018-01-30 10:00:00", "2018-01-31 23:59:59", "2018-02-01 00:00:00"],
        "order_estimated_delivery_date": ["2018-02-10 00:00:00", "2018-02-12 00:00:00", "2018-03-01 00:00:00"],
    })


@pytest.fixture
def sources() -> dict[str, pl.DataFrame]:
    return {
        "orders": _orders(),
        "order_items": pl.DataFrame({
            "order_id": ["o1", "o1", "o2", "o3"],
            "order_item_id": [1, 2, 1, 1],
            "product_id": ["p1", "p2", "p1", "p2"],
            "seller_id": ["s1", "s1", "s2", "s2"],
            "price": [10.0, 20.5, 10.0, 99.99],
            "freight_value": [1.5, 2.25, 0.0, 10.01],
        }),
        "customers": pl.DataFrame({
            "customer_id": ["c1", "c2", "c3"],
            "customer_unique_id": ["u1", "u1", "u2"],
            "customer_zip_code_prefix": [1001, 1001, 9999],
        }),
        "products": pl.DataFrame({
            "product_id": ["p1", "p2"],
            "product_category_name": ["perfumaria", None],
            "product_name_lenght": [10, 12],
            "product_description_lenght": [50, 60],
            "product_photos_qty": [2, 1],
            "product_weight_g": [500, 100],
            "product_length_cm": [10, 1],
            "product_height_cm": [5, 1],
            "product_width_cm": [4, 1],
        }),
        "sellers": pl.DataFrame({"seller_id": ["s1", "s2"], "seller_zip_code_prefix": [1001, 1002]}),
        "geolocation": pl.DataFrame({
            "geolocation_zip_code_prefix": [1001, 1001, 1001, 1002],
            "geolocation_lat": [-23.5, -23.6, 45.0, -22.9],
            "geolocation_lng": [-46.6, -46.7, 9.0, -43.1],
            "geolocation_city": ["sao paulo", "sao paulo", "sp", "rio"],
            "geolocation_state": ["SP", "SP", "SP", "RJ"],
        }),
        "categories": pl.DataFrame({
            "product_category_name": ["perfumaria"], "product_category_name_english": ["perfumery"],
        }),
    }


@pytest.fixture
def raw_dir(tmp_path, sources):
    for name, (filename, _) in SOURCES.items():
        sources[name].write_csv(tmp_path / filename)
    return tmp_path
