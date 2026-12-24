from datetime import date

from ETL.transform import build_warehouse


def test_geography_uses_most_common_city_and_median_coordinates(sources):
    geo = build_warehouse(sources)["dim_geography"]
    sp = geo.filter(geo["zip_code_prefix"] == 1001).row(0, named=True)
    assert sp["city_name"] == "sao paulo"
    assert sp["latitude"] == -23.5  # the 45.0 outlier does not move the median


def test_surrogate_keys_are_repeatable(sources):
    first = build_warehouse(sources)
    shuffled = {name: df.sample(fraction=1.0, shuffle=True, seed=7) for name, df in sources.items()}
    second = build_warehouse(shuffled)
    for name in first:
        assert first[name].equals(second[name]), name


def test_product_volume_and_translation(sources):
    products = build_warehouse(sources)["dim_product"]
    p1 = products.filter(products["product_id"] == "p1").row(0, named=True)
    assert p1["product_volume_cm3"] == 200
    assert p1["product_category_name_english"] == "perfumery"


def test_date_dimension_is_continuous(sources):
    dates = build_warehouse(sources)["dim_date"]
    assert dates["full_date"].min() == date(2018, 1, 30)
    assert dates["full_date"].max() == date(2018, 3, 1)
    assert dates.height == 31
    jan31 = dates.filter(dates["date_key"] == 20180131).row(0, named=True)
    assert jan31["is_month_end"] and not jan31["is_month_start"]
    assert jan31["month_year"] == "2018-01" and jan31["quarter_label"] == "2018Q1"


def test_fact_measures_and_keys(sources):
    tables = build_warehouse(sources)
    fact = tables["fact_sales"]
    assert fact.height == 4
    assert fact["total_sales_amount"].to_list() == [11.5, 22.75, 10.0, 110.0]
    assert fact["purchase_date_key"].to_list() == [20180130, 20180130, 20180131, 20180201]
    assert fact.null_count().sum_horizontal()[0] == 0
