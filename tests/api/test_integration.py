"""End to end: CSV files -> ETL -> Postgres -> derived tables -> HTTP API, with known answers."""

import csv
import gzip
import io

import polars as pl
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from ETL.config import get_db_engine
from ETL.exceptions import ETLError
from ETL.pipeline import run_pipeline
from tests.api.conftest import SERVER_URL, TEST_DB

pytestmark = pytest.mark.integration

API = "/api/v1"


def _write_sources(directory, sources):
    from ETL.extract import SOURCES
    for name, (filename, _) in SOURCES.items():
        sources[name].write_csv(directory / filename)


@pytest.fixture(scope="module")
def sources() -> dict[str, pl.DataFrame]:
    """Three customers: u1 orders twice (repeat), u2 once (new), u3 once for R$ 1,500 (vip)."""
    return {
        "orders": pl.DataFrame({
            "order_id": ["o1", "o2", "o3", "o4"], "customer_id": ["c1", "c2", "c3", "c4"],
            "order_purchase_timestamp": ["2018-01-05 10:00:00", "2018-02-05 10:00:00", "2018-02-06 10:00:00",
                                         "2018-02-07 10:00:00"],
            "order_estimated_delivery_date": ["2018-03-01 00:00:00"] * 4,
        }),
        "order_items": pl.DataFrame({
            "order_id": ["o1", "o1", "o2", "o3", "o4"], "order_item_id": [1, 2, 1, 1, 1],
            "product_id": ["p1", "p2", "p1", "p2", "p1"],
            "seller_id": ["a" * 32, "a" * 32, "b" * 32, "a" * 32, "b" * 32],
            "price": [100.0, 50.0, 30.0, 20.0, 1400.0], "freight_value": [10.0, 5.0, 3.0, 2.0, 100.0],
        }),
        "customers": pl.DataFrame({
            "customer_id": ["c1", "c2", "c3", "c4"],
            "customer_unique_id": ["1" * 32, "1" * 32, "2" * 32, "3" * 32],
            "customer_zip_code_prefix": [1001, 1001, 1002, 9999],
        }),
        "products": pl.DataFrame({
            "product_id": ["p1", "p2"], "product_category_name": ["brinquedos", None],
            "product_name_lenght": [1, 1], "product_description_lenght": [1, 1], "product_photos_qty": [1, 1],
            "product_weight_g": [1, 1], "product_length_cm": [1, 1], "product_height_cm": [1, 1],
            "product_width_cm": [1, 1],
        }),
        "sellers": pl.DataFrame({"seller_id": ["a" * 32, "b" * 32], "seller_zip_code_prefix": [1001, 1002]}),
        "geolocation": pl.DataFrame({
            "geolocation_zip_code_prefix": [1001, 1002], "geolocation_lat": [-23.5, -22.9],
            "geolocation_lng": [-46.6, -43.1], "geolocation_city": ["sao paulo", "rio de janeiro"],
            "geolocation_state": ["SP", "RJ"],
        }),
        "categories": pl.DataFrame({
            "product_category_name": ["brinquedos"], "product_category_name_english": ["toys"]}),
    }


@pytest.fixture(scope="module")
def db():
    """An empty database; the pipeline creates its own schema."""
    server = create_engine(SERVER_URL.set(drivername="postgresql+psycopg"), isolation_level="AUTOCOMMIT")
    with server.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB}"))
    engine = get_db_engine()
    yield engine
    engine.dispose()
    with server.connect() as conn:
        conn.execute(text(f"DROP DATABASE {TEST_DB} WITH (FORCE)"))
    server.dispose()


@pytest.fixture(scope="module")
def client(db, sources, tmp_path_factory):
    directory = tmp_path_factory.mktemp("raw")
    _write_sources(directory, sources)
    run_pipeline(db, directory)
    from app.core import warehouse
    from app.main import app
    shipped = warehouse.SEGMENT_ASSIGNMENTS
    warehouse.SEGMENT_ASSIGNMENTS = directory / "assignments.csv.gz"
    write_personas(warehouse.SEGMENT_ASSIGNMENTS, "Loyal Repeat Buyers")
    with TestClient(app) as test_client:
        yield test_client
    warehouse.SEGMENT_ASSIGNMENTS = shipped


def write_personas(path, first: str) -> None:
    rows = ["customer_unique_id,cluster_id,persona,confidence_score,model_version", f"{'1' * 32},0,{first},0.9,2.0",
            f"{'2' * 32},1,Everyday Buyers,0.5,2.0"]
    path.write_bytes(gzip.compress("\n".join(rows).encode()))


def get(client, path, status=200):
    response = client.get(API + path)
    assert response.status_code == status, response.text
    return response.json()["data"]


def test_health_reports_ready(client):
    body = client.get(f"{API}/health").json()
    assert body["status"] == "ok" and body["warehouse"] == "ready"


def test_executive_totals(client):
    data = get(client, "/executive")
    assert data["kpis"]["total_revenue"]["value"] == 1720
    assert data["kpis"]["total_orders"]["value"] == 4
    assert data["kpis"]["total_customers"]["value"] == 3
    assert data["customer_snapshot"]["repeat_customers"] == 1


@pytest.mark.parametrize("path", ["/executive", "/sales", "/customers", "/products", "/geography", "/insights",
                                  "/executive-summary", "/customers/segments-reconciliation", "/filters",
                                  "/segmentation", "/forecasting", "/forecasting/drift", "/reports"])
def test_every_endpoint_answers_the_same_twice(client, path):
    assert get(client, path) == get(client, path)


@pytest.mark.parametrize(("query", "revenue", "orders", "customers"), [
    ("segment=repeat", 198, 2, 1), ("segment=new", 22, 1, 1), ("segment=vip", 1500, 1, 1),
    ("state=sp", 198, 2, 1), ("state=unknown", 1500, 1, 1), ("month=2018-02", 1555, 3, 3),
    ("category=toys", 1643, 3, 2), ("category=uncategorized", 77, 2, 2), ("seller=" + "a" * 32, 187, 2, 2),
    ("category=toys&state=SP&month=2018-01", 110, 1, 1), ("state=SP&segment=all", 198, 2, 1),
    ("state=AC", 0, 0, 0),
])
def test_filters_give_exact_totals_everywhere(client, query, revenue, orders, customers):
    kpis = get(client, f"/executive?{query}")["kpis"]
    assert (kpis["total_revenue"]["value"], kpis["total_orders"]["value"]) == (revenue, orders)
    assert kpis["total_customers"]["value"] == customers
    assert get(client, f"/customers?{query}")["kpis"]["total_customers"]["value"] == customers
    assert get(client, f"/sales?{query}")["kpis"]["total_revenue"]["value"] == revenue
    products = get(client, f"/products?{query}")
    assert sum(c["total_revenue"] for c in products["categories"]) == pytest.approx(revenue)
    get(client, f"/executive-summary?{query}")
    get(client, f"/insights?{query}")


def test_repeat_customers_are_counted_with_a_category_filter(client):
    """Regression: grouping by the per-order customer_key made the repeat rate zero."""
    assert get(client, "/customers?category=toys")["snapshot"]["repeat_customers"] == 1


def test_breakdowns_add_up_to_the_total(client):
    total = get(client, "/executive")["kpis"]["total_revenue"]["value"]
    sales = get(client, "/sales")
    for key in ("monthly_trend", "categories", "sales_by_state"):
        assert sum(row["total_revenue"] for row in sales[key]) == pytest.approx(total), key
    assert sum(t["tier_revenue"] for t in get(client, "/customers")["spending_tiers"]) == pytest.approx(total)
    assert all(c["total_items_sold"] > 0 for c in get(client, "/executive")["top_categories"])


def test_geography_says_it_ignores_the_state_filter(client):
    data = get(client, "/geography?state=SP&month=2018-02")
    assert data["scope"] == {"applied": {"month": "2018-02"}, "ignored": ["state"]}
    assert {s["state_code"] for s in data["states"]} == {"SP", "RJ", "unknown"}


def test_reports_page_without_overlap_and_export_everything(client):
    pages = [get(client, f"/reports/customer_summary/data?page={p}&page_size=1") for p in (1, 2, 3)]
    ids = [p["rows"][0]["customer_unique_id"] for p in pages]
    assert ids == ["3" * 32, "1" * 32, "2" * 32]
    assert pages[0]["pagination"] == {"page": 1, "page_size": 1, "total_items": 3, "total_pages": 3}
    assert pages[0]["rows"][0]["lifetime_revenue"] == 1500.0
    assert pages[0]["rows"][0]["is_repeat_customer"] is False
    export = client.get(f"{API}/reports/customer_summary/export")
    assert 'filename="customer_summary.csv"' in export.headers["Content-Disposition"]
    rows = list(csv.DictReader(io.StringIO(export.text)))
    assert [r["customer_unique_id"] for r in rows] == ids


def test_customer_profile(client):
    profile = get(client, "/customers/" + "1" * 32)
    assert profile["segment"] == "repeat" and profile["total_orders"] == 2
    assert profile["purchased_categories"] == ["toys", "uncategorized"]
    assert profile["persona"] == "Loyal Repeat Buyers"
    assert get(client, "/customers/" + "3" * 32)["persona"] is None
    get(client, "/customers/" + "9" * 32, status=404)
    get(client, "/customers/not-an-id", status=422)


def test_reconciliation_counts_every_customer_once(client):
    data = get(client, "/customers/segments-reconciliation")
    cells = {(c["rule_segment"], c["persona"]): c["customer_count"] for c in data["matrix"]}
    assert cells == {("repeat", "Loyal Repeat Buyers"): 1, ("new", "Everyday Buyers"): 1, ("vip", "Unassigned"): 1}
    assert data["segment_totals"] == {"new": 1, "repeat": 1, "vip": 1}


def test_retrained_personas_are_loaded_without_new_sales(client):
    """Regression: personas were only reloaded together with a changed fact table."""
    from app.core import warehouse
    write_personas(warehouse.SEGMENT_ASSIGNMENTS, "Basket Builders")
    assert client.portal.call(warehouse.refresh_if_changed) is True
    assert get(client, "/customers/" + "1" * 32)["persona"] == "Basket Builders"
    assert client.portal.call(warehouse.refresh_if_changed) is False


def test_insights_never_describe_another_state(client):
    """Regression: the state view showed the geography insights of the whole country."""
    assert "Geography" in {i["domain"] for i in get(client, "/insights")["insights"]}
    assert "Geography" not in {i["domain"] for i in get(client, "/insights?state=SP")["insights"]}


@pytest.mark.parametrize("query", ["segment=new", "segment=repeat", "month=2018-02"])
def test_repeat_rate_is_not_judged_where_it_means_nothing(client, query):
    report = get(client, f"/executive-summary?{query}")
    assert not any("second order" in risk for risk in report["key_risks"])
    assert not any("repeat" in i["title"] or "more than once" in i["title"]
                   for i in get(client, f"/insights?{query}")["insights"])


def test_search_matches_names_and_codes(client):
    assert {"kind": "state", "value": "SP", "label": "São Paulo"} in get(client, "/search?q=são")["results"]
    assert get(client, "/search?q=toy")["results"][0]["value"] == "toys"
    get(client, "/search?q=x", status=422)


@pytest.mark.parametrize("path", [
    "/executive?month=2018-13", "/sales?segment=whale", "/reports/monthly_sales/data?page=0"])
def test_bad_input_is_422(client, path):
    get(client, path, status=422)


def test_unknown_report_is_404(client):
    get(client, "/reports/users/data", status=404)


def test_failed_etl_leaves_the_warehouse_untouched(client, db, sources, tmp_path):
    """Regression: the pipeline used to wipe every table before looking for the source files."""
    with pytest.raises(ETLError):
        run_pipeline(db, tmp_path)
    broken = {**sources, "customers": sources["customers"].head(2)}
    _write_sources(tmp_path, broken)
    with pytest.raises(ETLError):
        run_pipeline(db, tmp_path)
    with db.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM fact_sales")).scalar_one() == 5


def test_api_picks_up_a_new_etl_run_without_restart(client, db, sources, tmp_path):
    """Regression: derived tables were built once and stayed stale after every later ETL run."""
    from app.core.warehouse import refresh_if_changed
    items = sources["order_items"].with_columns((pl.col("price") * 2).alias("price"))
    _write_sources(tmp_path, {**sources, "order_items": items})
    before = get(client, "/executive")["kpis"]["total_revenue"]["value"]
    run_pipeline(db, tmp_path)
    assert client.portal.call(refresh_if_changed) is True
    assert client.portal.call(refresh_if_changed) is False
    assert get(client, "/executive")["kpis"]["total_revenue"]["value"] == before + 1600


def test_read_only_mode_serves_without_writing(client, monkeypatch):
    """Serverless hosts use a login that cannot write: adopt the prepared tables, never rebuild."""
    from app.core import warehouse
    namespace = warehouse.cache.namespace
    monkeypatch.setattr(warehouse.settings, "warehouse_read_only", True)
    monkeypatch.setattr(warehouse, "_refresh", None)
    monkeypatch.setattr(warehouse.cache, "namespace", "init")
    body = client.get(f"{API}/health").json()
    assert body["status"] == "ok" and warehouse.cache.namespace == namespace


def test_seed_never_overwrites_an_existing_warehouse(client, db):
    from ETL.seed import seed
    assert seed(db) is False
    with db.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM fact_sales")).scalar_one() == 5
