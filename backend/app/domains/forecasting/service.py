"""Serves the artifacts written by ML/train_forecast.py. No model runs in the API."""

from functools import lru_cache
from pathlib import Path

from app.domains.forecasting.schemas import ForecastResponse

ARTIFACT = Path(__file__).resolve().parents[2] / "ml" / "forecasting" / "forecast.json"


@lru_cache
def get_forecast() -> ForecastResponse:
    return ForecastResponse.model_validate_json(ARTIFACT.read_bytes())
