from fastapi import APIRouter

from app.domains.geography.schemas import GeographyResponse
from app.domains.geography.service import get_geography_analytics
from app.shared.filters import FilterParams
from app.shared.schemas import APIResponse

router = APIRouter(prefix="/geography", tags=["Geography"])


@router.get("")
async def geography_analytics(filters: FilterParams) -> APIResponse[GeographyResponse]:
    """Revenue, orders, customers and freight for every state."""
    return APIResponse(data=await get_geography_analytics(filters))
