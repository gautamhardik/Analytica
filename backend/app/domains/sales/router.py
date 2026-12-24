from fastapi import APIRouter

from app.domains.sales.schemas import SalesResponse
from app.domains.sales.service import get_sales_analytics
from app.shared.filters import FilterParams
from app.shared.schemas import APIResponse

router = APIRouter(prefix="/sales", tags=["Sales"])


@router.get("")
async def sales_analytics(filters: FilterParams) -> APIResponse[SalesResponse]:
    """Revenue trend, every category and every state for the current filters."""
    return APIResponse(data=await get_sales_analytics(filters))
