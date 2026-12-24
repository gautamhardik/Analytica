"""Report catalogue, paging and CSV export. Table and column names come only from the catalogue."""

import csv
import io
import math
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import text

from app.core.database import engine, fetch_all, fetch_one
from app.domains.reports.schemas import ColumnType, Pagination, ReportColumn, ReportDefinition, ReportPage


@dataclass(frozen=True)
class Report:
    definition: ReportDefinition
    table: str
    order_by: str


def _report(id_: str, name: str, description: str, category: str, table: str, order_by: str,
            **columns: ColumnType) -> Report:
    return Report(
        ReportDefinition(
            id=id_, name=name, description=description, category=category,
            columns=[ReportColumn(name=c, label=c.replace("_", " ").title(), type=t) for c, t in columns.items()],
        ),
        table, order_by,
    )


# Every ORDER BY ends in the primary key, so pages never overlap.
REPORTS = {r.definition.id: r for r in [
    _report("monthly_sales", "Monthly Sales", "Revenue, orders, customers and AOV by month.", "Sales",
            "reporting_sales_summary", "order_month",
            order_month="text", total_revenue="money", total_orders="integer", total_customers="integer",
            average_order_value="money"),
    _report("category_performance", "Category Performance", "Revenue, orders and price by product category.",
            "Products", "reporting_category_summary", "total_revenue DESC, product_category",
            product_category="text", total_revenue="money", total_orders="integer", total_items_sold="integer",
            average_item_price="money"),
    _report("state_summary", "State Revenue", "Revenue, orders, customers and freight by customer state.",
            "Geography", "reporting_state_summary", "total_revenue DESC, state_code",
            state_code="text", total_revenue="money", total_orders="integer", total_customers="integer",
            total_freight_cost="money"),
    _report("customer_summary", "Customer Lifetime", "Lifetime spend, orders and segment per customer.",
            "Customers", "reporting_customer_summary", "lifetime_revenue DESC, customer_unique_id",
            customer_unique_id="text", segment="text", lifetime_revenue="money", total_orders="integer",
            total_items_purchased="integer", average_order_value="money", is_repeat_customer="boolean",
            last_order_date="date"),
    _report("seller_summary", "Seller Performance", "Orders fulfilled and revenue by seller.", "Sellers",
            "reporting_seller_summary", "total_revenue_generated DESC, seller_id",
            seller_id="text", seller_city="text", seller_state="text", orders_fulfilled="integer",
            items_sold="integer", total_revenue_generated="money"),
]}


def _to_json(value: Any, type_: ColumnType) -> str | int | float | bool | None:
    if value is None:
        return None
    if type_ == "boolean":
        return bool(value)
    if isinstance(value, Decimal):
        return float(value)
    return value.isoformat() if isinstance(value, date) else value


def _select(report: Report) -> str:
    columns = ", ".join(c.name for c in report.definition.columns)
    return f"SELECT {columns} FROM {report.table} ORDER BY {report.order_by}"


async def get_report_page(report: Report, page: int, page_size: int) -> ReportPage:
    total = (await fetch_one(f"SELECT COUNT(*) AS n FROM {report.table}") or {"n": 0})["n"]
    rows = await fetch_all(f"{_select(report)} LIMIT :limit OFFSET :offset",
                           {"limit": page_size, "offset": (page - 1) * page_size})
    types = {c.name: c.type for c in report.definition.columns}
    return ReportPage(
        columns=report.definition.columns,
        rows=[{k: _to_json(v, types[k]) for k, v in row.items()} for row in rows],
        pagination=Pagination(page=page, page_size=page_size, total_items=total,
                              total_pages=math.ceil(total / page_size)),
    )


def _csv_cell(value: Any) -> Any:
    """Neutralise text that a spreadsheet would run as a formula; booleans become 1 and 0."""
    if isinstance(value, bool):
        return int(value)
    return f"'{value}" if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


async def stream_report_csv(report: Report) -> AsyncIterator[str]:
    """Yield the whole report as CSV without holding it in memory."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([c.name for c in report.definition.columns])
    async with engine.connect() as conn:
        result = await conn.stream(text(_select(report)))
        async for batch in result.partitions(1000):
            writer.writerows([_csv_cell(v) for v in row] for row in batch)
            yield buffer.getvalue()
            buffer.seek(0)
            buffer.truncate()
    if buffer.tell():
        yield buffer.getvalue()
