from fastapi import APIRouter

from app.domains.products.schemas import ProductsResponse
from app.domains.products.service import get_products_analytics
from app.shared.filters import FilterParams
from app.shared.schemas import APIResponse

router = APIRouter(prefix="/products", tags=["Products & Sellers"])


@router.get("")
async def products_analytics(filters: FilterParams) -> APIResponse[ProductsResponse]:
    """Category performance and the top 20 sellers."""
    return APIResponse(data=await get_products_analytics(filters))
