"""Executive overview: headline KPIs, trend, leaders and insights in one response."""

import asyncio

from app.core.cache import cache
from app.domains.executive.schemas import ExecutiveResponse
from app.domains.insights.engine import executive_insights
from app.shared import queries
from app.shared.builders import category_metrics, customer_snapshot, monthly_points, state_metrics
from app.shared.filters import Filters
from app.shared.schemas import Scope
from app.shared.utils import count_card, money_card, monthly_growth

TOP_N = 5


async def get_executive_dashboard(filters: Filters) -> ExecutiveResponse:
    async def load() -> ExecutiveResponse:
        calendar, totals, months, categories, states, stats = await asyncio.gather(
            queries.calendar(), queries.totals(filters), queries.by_month(filters),
            queries.by_category(filters), queries.by_state(filters), queries.customer_stats(filters),
        )
        revenue, orders = float(totals["revenue"]), int(totals["orders"])
        revenue_growth = monthly_growth(months, calendar, filters.month, "revenue")
        order_growth = monthly_growth(months, calendar, filters.month, "orders")
        top_categories, top_states = category_metrics(categories), state_metrics(states)
        snapshot = customer_snapshot(stats)
        return ExecutiveResponse(
            scope=Scope.of(filters),
            kpis={
                "total_revenue": money_card("Total Revenue", revenue, revenue_growth),
                "total_orders": count_card("Total Orders", orders, order_growth),
                "total_customers": count_card("Total Customers", int(totals["customers"])),
                "average_order_value": money_card("Average Order Value", revenue / orders if orders else 0.0),
            },
            monthly_trend=monthly_points(months, calendar),
            top_categories=top_categories[:TOP_N],
            top_states=top_states[:TOP_N],
            customer_snapshot=snapshot,
            insights=executive_insights(
                revenue_growth, order_growth, top_states, snapshot, filters.repeat_rate_is_meaningful),
        )

    return await cache.get_or_load(filters.cache_key("executive"), ExecutiveResponse, load)
