"""Export the static files the web app needs from a running API and warehouse.

    python -m scripts.export_app_data http://localhost:8000/api/v1

The export makes about 900 requests: start that API with RATE_LIMIT_PER_MINUTE=10000.

* frontend/public/data/brazil.json   zip-code coordinates that draw the map (always used)
* frontend/public/demo/*.json        API responses for demo mode: one file without filters and
                                     one per single filter value, exactly as the API returned them
"""

import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import text

from ETL.config import get_db_engine

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "frontend" / "public"

FILTERED = ["executive", "sales", "customers", "products", "geography", "insights", "executive-summary"]
UNFILTERED = ["filters", "customers/segments-reconciliation", "segmentation", "forecasting", "forecasting/drift",
              "reports", "health"]
REPORT_ROWS = 100

# Points outside this box are geocoding errors in the source file.
BRAZIL_SQL = """
    SELECT g.state_code, g.latitude, g.longitude, COUNT(DISTINCT f.order_id) AS orders
    FROM dim_geography g
    LEFT JOIN dim_customer c USING (geography_key)
    LEFT JOIN fact_sales f USING (customer_key)
    WHERE g.latitude BETWEEN -34 AND 5.5 AND g.longitude BETWEEN -74 AND -34.5
    GROUP BY g.geography_key, g.state_code, g.latitude, g.longitude
    ORDER BY g.state_code, g.geography_key
"""


def write(path: Path, data: object) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    return path.stat().st_size


def export_map() -> None:
    with get_db_engine().connect() as conn:
        rows = conn.execute(text(BRAZIL_SQL)).all()
    states = sorted({r.state_code for r in rows})
    index = {code: i for i, code in enumerate(states)}
    # Flat list of [longitude x100, latitude x100, state, orders] to keep the file small.
    flat = [v for r in rows
            for v in (round(float(r.longitude) * 100), round(float(r.latitude) * 100), index[r.state_code], r.orders)]
    size = write(PUBLIC / "data" / "brazil.json", {"states": states, "points": flat})
    print(f"brazil.json: {len(rows):,} zip codes, {size / 1024:.0f} KB")


def export_demo(base: str) -> None:
    def get(path: str) -> object:
        with urllib.request.urlopen(f"{base}/{path}", timeout=60) as response:  # noqa: S310
            body = json.load(response)
        return body["data"] if "success" in body else body

    options = get("filters")
    demo = PUBLIC / "demo"
    for old in demo.glob("*.json"):
        old.unlink()

    base_file = {name: get(name) for name in UNFILTERED + FILTERED}
    for report in base_file["reports"]["reports"]:
        path = f"reports/{report['id']}/data"
        page = get(f"{path}?page_size={REPORT_ROWS}")
        base_file[path] = page
    for customer in base_file["customers"]["top_customers"]:
        path = f"customers/{customer['customer_unique_id']}"
        base_file[path] = get(path)
    total = write(demo / "all.json", base_file)

    values = [("month", m["month"]) for m in options["months"]]
    for key, group in (("state", "states"), ("category", "categories"), ("segment", "segments")):
        values += [(key, o["value"]) for o in options[group]]

    def export_one(item: tuple[str, str]) -> int:
        query = urllib.parse.urlencode([item])
        name = re.sub(r"[^a-z0-9_-]", "", f"{item[0]}-{item[1]}".lower())
        return write(demo / f"{name}.json", {endpoint: get(f"{endpoint}?{query}") for endpoint in FILTERED})

    with ThreadPoolExecutor(4) as pool:
        total += sum(pool.map(export_one, values))
    print(f"demo: {len(values) + 1} files, {total / 1024 / 1024:.1f} MB")


if __name__ == "__main__":
    export_map()
    export_demo(sys.argv[1].rstrip("/"))
