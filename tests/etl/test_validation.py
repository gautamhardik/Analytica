import polars as pl
import pytest

from ETL.exceptions import ValidationError
from ETL.transform import build_warehouse
from ETL.validation import (
    validate_business_rules,
    validate_grain_uniqueness,
    validate_revenue_reconciliation,
    validate_warehouse,
)


def test_valid_warehouse_passes_and_counts_orphans(sources):
    warnings = validate_warehouse(build_warehouse(sources), sources)
    assert warnings["dim_customer"] == 1  # zip 9999 has no geolocation row
    assert warnings["dim_product"] == 1  # p2 has no category
    assert warnings["fact_sales"] == 0


def test_duplicate_grain_is_rejected():
    df = pl.DataFrame({"order_id": ["o1", "o1"], "order_item_id": [1, 1]})
    with pytest.raises(ValidationError, match="1 duplicate"):
        validate_grain_uniqueness(df, ["order_id", "order_item_id"], "fact_sales")


@pytest.mark.parametrize("price", [-10.0, None, float("nan")])
def test_bad_money_is_rejected(price):
    df = pl.DataFrame({"price": [price], "freight_value": [5.0], "total_sales_amount": [5.0], "quantity": [1]},
                      schema_overrides={"price": pl.Float64})
    with pytest.raises(ValidationError, match="price"):
        validate_business_rules(df)


def test_lost_item_fails_validation(sources):
    tables = build_warehouse(sources)
    tables["fact_sales"] = tables["fact_sales"].head(3)
    with pytest.raises(ValidationError, match="fact_sales"):
        validate_warehouse(tables, sources)
    with pytest.raises(ValidationError, match="reconciliation"):
        validate_revenue_reconciliation(sources["order_items"], tables["fact_sales"])


def test_item_with_unknown_customer_fails(sources):
    sources["customers"] = sources["customers"].head(2)
    with pytest.raises(ValidationError, match="customer_key"):
        validate_warehouse(build_warehouse(sources), sources)
