"""Turn query rows into the response models that several domains share."""

from app.domains.executive.schemas import CategoryMetric, CustomerSnapshot, MonthlyPoint, StateMetric
from app.shared.queries import Calendar, Row
from app.shared.utils import share_pct


def monthly_points(rows: list[Row], calendar: Calendar) -> list[MonthlyPoint]:
    """One point per calendar month; months without sales in this scope are zero, not missing."""
    by_month = {r["month"]: r for r in rows}
    points = []
    for month in calendar.months:
        row = by_month.get(month.month)
        revenue = float(row["revenue"]) if row else 0.0
        orders = int(row["orders"]) if row else 0
        points.append(MonthlyPoint(
            order_month=month.month, total_revenue=revenue, total_orders=orders,
            total_customers=int(row["customers"]) if row else 0,
            average_order_value=round(revenue / orders, 2) if orders else 0.0,
            complete=month.complete,
        ))
    return points


def category_metrics(rows: list[Row]) -> list[CategoryMetric]:
    total = sum(float(r["revenue"]) for r in rows)
    return [
        CategoryMetric(
            product_category=r["category"], total_revenue=float(r["revenue"]), total_orders=int(r["orders"]),
            total_items_sold=int(r["items"]), average_item_price=round(float(r["avg_price"]), 2),
            revenue_share_pct=share_pct(float(r["revenue"]), total),
        )
        for r in rows
    ]


def state_metrics(rows: list[Row]) -> list[StateMetric]:
    total = sum(float(r["revenue"]) for r in rows)
    return [
        StateMetric(
            state_code=r["state"], total_revenue=float(r["revenue"]), total_orders=int(r["orders"]),
            total_customers=int(r["customers"]), total_freight_cost=float(r["freight"]),
            revenue_share_pct=share_pct(float(r["revenue"]), total),
        )
        for r in rows
    ]


def customer_snapshot(stats: Row) -> CustomerSnapshot:
    total, repeat = int(stats["customers"]), int(stats["repeat_customers"])
    return CustomerSnapshot(
        total_customers=total, repeat_customers=repeat, one_time_customers=total - repeat,
        repeat_pct=share_pct(repeat, total),
    )
