from fastapi import APIRouter

from app.domains.forecasting.drift import get_drift
from app.domains.forecasting.schemas import DriftReport, ForecastResponse
from app.domains.forecasting.service import get_forecast
from app.shared.schemas import APIResponse

router = APIRouter(prefix="/forecasting", tags=["Forecasting (ML)"])


@router.get("")
async def forecast() -> APIResponse[ForecastResponse]:
    """Daily revenue forecast, its backtest and the models it was compared with (whole platform)."""
    return APIResponse(data=get_forecast())


@router.get("/drift")
async def drift() -> APIResponse[DriftReport]:
    """Whether recent sales still resemble the training data."""
    return APIResponse(data=await get_drift())
