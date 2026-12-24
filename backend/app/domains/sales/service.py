"""Sales analytics: revenue trend, category mix and leading states."""

import asyncio

from app.core.cache import cache
from app.domains.insights.engine import sales_insights
from app.domains.sales.schemas import SalesResponse
from app.shared import queries
from app.shared.builders import category_metrics, monthly_points, state_metrics
from app.shared.filters import Filters
from app.shared.schemas import Scope
from app.shared.utils import count_card, money_card, monthly_growth


async def get_sales_analytics(filters: Filters) -> SalesResponse:
    async def load() -> SalesResponse:
        calendar, totals, months, categories, states = await asyncio.gather(
            queries.calendar(), queries.totals(filters), queries.by_month(filters),
            queries.by_category(filters), queries.by_state(filters),
        )
        revenue, orders = float(totals["revenue"]), int(totals["orders"])
        revenue_growth = monthly_growth(months, calendar, filters.month, "revenue")
        order_growth = monthly_growth(months, calendar, filters.month, "orders")
        trend, mix = monthly_points(months, calendar), category_metrics(categories)
        return SalesResponse(
            scope=Scope.of(filters),
            kpis={
                "total_revenue": money_card("Total Revenue", revenue, revenue_growth),
                "total_orders": count_card("Total Orders", orders, order_growth),
                "average_order_value": money_card("Average Order Value", revenue / orders if orders else 0.0),
            },
            monthly_trend=trend,
            categories=mix,
            sales_by_state=state_metrics(states),
            insights=sales_insights(mix, trend, revenue_growth),
        )

    return await cache.get_or_load(filters.cache_key("sales"), SalesResponse, load)
