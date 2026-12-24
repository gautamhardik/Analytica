import asyncio
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from app.domains.customers.service import get_customer_analytics
from app.domains.executive.service import get_executive_dashboard
from app.domains.geography.service import get_geography_analytics
from app.domains.products.service import get_products_analytics
from app.domains.sales.service import get_sales_analytics
from app.shared.filters import FilterParams
from app.shared.schemas import APIResponse, Insight, Scope

router = APIRouter(prefix="/insights", tags=["Insights"])


class DomainInsight(Insight):
    domain: Literal["Executive", "Sales", "Customers", "Products", "Geography"]


class InsightsResponse(BaseModel):
    scope: Scope
    insights: list[DomainInsight]


@router.get("")
async def all_insights(filters: FilterParams) -> APIResponse[InsightsResponse]:
    """Insights from every domain, without repeats of the same headline.

    Geography compares states, so it has nothing to say about a view filtered to one state.
    """
    results = await asyncio.gather(
        get_executive_dashboard(filters), get_sales_analytics(filters), get_customer_analytics(filters),
        get_products_analytics(filters), get_geography_analytics(filters),
    )
    seen: set[str] = set()
    insights = []
    for domain, result in zip(("Executive", "Sales", "Customers", "Products", "Geography"), results, strict=True):
        if domain == "Geography" and filters.state:
            continue
        for insight in result.insights:
            if insight.title not in seen:
                seen.add(insight.title)
                insights.append(DomainInsight(domain=domain, **insight.model_dump()))
    return APIResponse(data=InsightsResponse(scope=Scope.of(filters), insights=insights))
