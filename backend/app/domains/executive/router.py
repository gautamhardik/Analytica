from fastapi import APIRouter

from app.domains.executive.schemas import ExecutiveResponse
from app.domains.executive.service import get_executive_dashboard
from app.shared.filters import FilterParams
from app.shared.schemas import APIResponse

router = APIRouter(prefix="/executive", tags=["Executive"])


@router.get("")
async def executive_dashboard(filters: FilterParams) -> APIResponse[ExecutiveResponse]:
    """Headline KPIs, monthly trend, top categories and states, and insights."""
    return APIResponse(data=await get_executive_dashboard(filters))
