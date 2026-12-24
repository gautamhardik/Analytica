import asyncio

from fastapi import APIRouter

from app.core.cache import cache
from app.domains.customers.service import get_customer_analytics
from app.domains.exec_summary.engine import build_executive_report
from app.domains.exec_summary.schemas import ExecutiveReport
from app.domains.executive.service import get_executive_dashboard
from app.domains.forecasting.service import get_forecast
from app.domains.segmentation.service import get_segmentation
from app.shared.filters import FilterParams
from app.shared.queries import inactive_customers
from app.shared.schemas import APIResponse

router = APIRouter(prefix="/executive-summary", tags=["Executive"])


@router.get("")
async def executive_summary(filters: FilterParams) -> APIResponse[ExecutiveReport]:
    """Written report assembled from every domain by fixed rules."""
    async def load() -> ExecutiveReport:
        executive, customers, inactive = await asyncio.gather(
            get_executive_dashboard(filters), get_customer_analytics(filters), inactive_customers(),
        )
        return build_executive_report(filters, executive, customers, inactive, get_segmentation(), get_forecast())

    return APIResponse(data=await cache.get_or_load(filters.cache_key("summary"), ExecutiveReport, load))
