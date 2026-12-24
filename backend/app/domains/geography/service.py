"""Geographic analytics. The state filter is ignored here: the point is to compare states."""

import asyncio

from app.core.cache import cache
from app.domains.geography.schemas import GeographyResponse
from app.domains.insights.engine import geography_insights
from app.shared import queries
from app.shared.builders import state_metrics
from app.shared.filters import Filters
from app.shared.schemas import Scope
from app.shared.utils import count_card, money_card


async def get_geography_analytics(filters: Filters) -> GeographyResponse:
    scope = Scope.of(filters, "state")
    filters = filters.without("state")

    async def load() -> GeographyResponse:
        totals, rows = await asyncio.gather(queries.totals(filters), queries.by_state(filters))
        states = state_metrics(rows)
        return GeographyResponse(
            scope=scope,
            kpis={
                "total_states": count_card("Active States", sum(s.state_code != "unknown" for s in states)),
                "total_revenue": money_card("Total Revenue", float(totals["revenue"])),
                "total_freight": money_card("Total Freight", float(totals["freight"])),
            },
            states=states,
            insights=geography_insights(states),
        )

    response = await cache.get_or_load(filters.cache_key("geography"), GeographyResponse, load)
    return response.model_copy(update={"scope": scope})
