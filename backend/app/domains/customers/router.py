from typing import Annotated

from fastapi import APIRouter, HTTPException, Path

from app.domains.customers.schemas import CustomerProfile, CustomersResponse, ReconciliationResponse
from app.domains.customers.service import get_customer_analytics, get_customer_profile, get_segment_reconciliation
from app.shared.filters import FilterParams
from app.shared.schemas import APIResponse

router = APIRouter(prefix="/customers", tags=["Customers"])


@router.get("")
async def customer_analytics(filters: FilterParams) -> APIResponse[CustomersResponse]:
    """Customer KPIs, spending tiers and top customers."""
    return APIResponse(data=await get_customer_analytics(filters))


@router.get("/segments-reconciliation")
async def segments_reconciliation() -> APIResponse[ReconciliationResponse]:
    """How the rule-based segments line up with the ML personas (whole platform)."""
    return APIResponse(data=await get_segment_reconciliation())


@router.get("/{customer_id}")
async def customer_profile(
    customer_id: Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")],
) -> APIResponse[CustomerProfile]:
    """One customer: segment, persona, spend and purchased categories."""
    profile = await get_customer_profile(customer_id)
    if profile is None:
        raise HTTPException(404, "Customer not found")
    return APIResponse(data=profile)
