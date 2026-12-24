"""Every analytical query used by the dashboard domains.

Orders have exactly one customer, state and month, so most questions are answered from the
order-level table. Category and seller filters switch to the item-level table.
"""

from calendar import monthrange
from collections import defaultdict
from dataclasses import dataclass
from statistics import median
from typing import Any

from pydantic import BaseModel

from app.core.cache import cache
from app.core.database import fetch_all, fetch_one
from app.shared.filters import Filters

Row = dict[str, Any]


@dataclass(frozen=True)
class Source:
    table: str
    revenue: str
    orders: str
    freight: str


ORDERS = Source("rpt_exec_orders", "SUM(revenue)", "COUNT(*)", "SUM(freight)")
ITEMS = Source("fact_sales_denormalized", "SUM(total_sales_amount)", "COUNT(DISTINCT order_id)", "SUM(freight_value)")


def _source(filters: Filters) -> Source:
    return ITEMS if filters.needs_item_grain else ORDERS


class Month(BaseModel):
    month: str
    orders: int
    complete: bool


class Calendar(BaseModel):
    """Months with sales. Growth is only computed between ``complete`` months: the dataset ramps
    up in 2016 and fades out in late August 2018, and a half-recorded month would look like a crash."""

    months: list[Month]

    def comparison(self, selected: str | None) -> tuple[str, str] | None:
        """(current, previous) month for growth: the selected or the latest complete month.

        None unless both months are complete and consecutive.
        """
        complete = [m.month for m in self.months if m.complete]
        current = selected or (complete[-1] if complete else None)
        if current not in complete:
            return None
        year, month = map(int, current.split("-"))
        previous = f"{year - (month == 1)}-{(month - 2) % 12 + 1:02d}"
        return (current, previous) if previous in complete else None


# A month is complete when at least 90% of its days have at least 40% of its median daily orders.
COMPLETE_DAYS_SHARE = 0.9
RECORDED_DAY_SHARE = 0.4


def build_calendar(daily: list[Row]) -> Calendar:
    """``daily``: rows of (month, day, orders), one per day with sales."""
    by_month: dict[str, list[int]] = defaultdict(list)
    for row in daily:
        by_month[row["month"]].append(int(row["orders"]))
    months = []
    for month in sorted(by_month):
        orders = by_month[month]
        days = monthrange(*map(int, month.split("-")))[1]
        recorded = sum(n >= RECORDED_DAY_SHARE * median(orders) for n in orders)
        months.append(Month(month=month, orders=sum(orders), complete=recorded >= COMPLETE_DAYS_SHARE * days))
    return Calendar(months=months)


async def calendar() -> Calendar:
    async def load() -> Calendar:
        return build_calendar(await fetch_all(
            "SELECT month_year AS month, order_date, COUNT(*) AS orders FROM rpt_exec_orders"
            " GROUP BY month_year, order_date"
        ))

    return await cache.get_or_load("calendar", Calendar, load)


async def totals(filters: Filters) -> Row:
    s = _source(filters)
    where, params = filters.where()
    row = await fetch_one(
        f"SELECT COALESCE({s.revenue}, 0) AS revenue, {s.orders} AS orders,"
        f" COUNT(DISTINCT customer_unique_id) AS customers, COALESCE(SUM(quantity), 0) AS items,"
        f" COALESCE({s.freight}, 0) AS freight, COUNT(DISTINCT state_code) AS states"
        f" FROM {s.table} {where}", params)
    return row or {}


async def by_month(filters: Filters) -> list[Row]:
    """Monthly totals. The month filter is ignored so the full trajectory stays visible."""
    filters = filters.without("month")
    s = _source(filters)
    where, params = filters.where()
    return await fetch_all(
        f"SELECT month_year AS month, {s.revenue} AS revenue, {s.orders} AS orders,"
        f" COUNT(DISTINCT customer_unique_id) AS customers"
        f" FROM {s.table} {where} GROUP BY month_year ORDER BY month_year", params)


async def by_category(filters: Filters) -> list[Row]:
    where, params = filters.where()
    return await fetch_all(
        f"SELECT product_category_name_english AS category, {ITEMS.revenue} AS revenue, {ITEMS.orders} AS orders,"
        f" SUM(quantity) AS items, SUM(price) / SUM(quantity) AS avg_price"
        f" FROM {ITEMS.table} {where} GROUP BY category ORDER BY revenue DESC, category", params)


async def by_state(filters: Filters) -> list[Row]:
    s = _source(filters)
    where, params = filters.where()
    return await fetch_all(
        f"SELECT state_code AS state, {s.revenue} AS revenue, {s.orders} AS orders,"
        f" COUNT(DISTINCT customer_unique_id) AS customers, {s.freight} AS freight"
        f" FROM {s.table} {where} GROUP BY state_code ORDER BY revenue DESC, state", params)


async def by_seller(filters: Filters, limit: int) -> list[Row]:
    where, params = filters.where()
    return await fetch_all(
        f"SELECT seller_id, MAX(seller_city) AS city, MAX(seller_state) AS state, {ITEMS.revenue} AS revenue,"
        f" {ITEMS.orders} AS orders, SUM(quantity) AS items"
        f" FROM {ITEMS.table} {where} GROUP BY seller_id ORDER BY revenue DESC, seller_id LIMIT :limit",
        {**params, "limit": limit})


def _per_customer(filters: Filters) -> tuple[str, dict[str, str]]:
    s = _source(filters)
    where, params = filters.where()
    return (
        f"SELECT customer_unique_id, {s.orders} AS orders, {s.revenue} AS spend, SUM(quantity) AS items"
        f" FROM {s.table} {where} GROUP BY customer_unique_id"
    ), params


async def customer_stats(filters: Filters) -> Row:
    inner, params = _per_customer(filters)
    row = await fetch_one(
        "SELECT COUNT(*) AS customers, COALESCE(SUM(orders > 1), 0) AS repeat_customers,"
        " COALESCE(AVG(spend), 0) AS avg_spend, COALESCE(AVG(orders), 0) AS avg_orders"
        f" FROM ({inner}) c", params)
    return row or {}


# Upper bound (exclusive) and label of each spending tier; the last tier is open-ended.
SPENDING_TIERS = [
    (50, "Under R$ 50"), (100, "R$ 50-100"), (200, "R$ 100-200"),
    (500, "R$ 200-500"), (1000, "R$ 500-1,000"), (None, "R$ 1,000+"),
]


async def spending_tiers(filters: Filters) -> list[Row]:
    inner, params = _per_customer(filters)
    cases = " ".join(f"WHEN spend < {bound} THEN {i}" for i, (bound, _) in enumerate(SPENDING_TIERS) if bound)
    rows = await fetch_all(
        f"SELECT CASE {cases} ELSE {len(SPENDING_TIERS) - 1} END AS tier, COUNT(*) AS customers,"
        f" SUM(spend) AS revenue, AVG(spend) AS avg_spend FROM ({inner}) c GROUP BY tier ORDER BY tier", params)
    return [{**row, "tier": SPENDING_TIERS[row["tier"]][1]} for row in rows]


async def top_customers(filters: Filters, limit: int) -> list[Row]:
    inner, params = _per_customer(filters)
    return await fetch_all(
        f"SELECT * FROM ({inner}) c ORDER BY spend DESC, customer_unique_id LIMIT :limit", {**params, "limit": limit})


INACTIVE_DAYS = 180


async def inactive_customers() -> Row:
    """Customers with no order in the last 180 days of the data (whole platform)."""
    row = await fetch_one(
        "SELECT COUNT(*) AS customers,"
        " COALESCE(SUM(last_order_date < (SELECT MAX(last_order_date) FROM reporting_filter_customer_orders)"
        f" - INTERVAL {INACTIVE_DAYS} DAY), 0) AS inactive FROM reporting_filter_customer_orders")
    return row or {}
