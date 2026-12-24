from typing import Literal

from pydantic import BaseModel


class CandidateResult(BaseModel):
    model: str
    validation_wape: float
    test_wape: float
    test_mae: float


class BacktestFold(BaseModel):
    start: str
    end: str
    wape: float
    mae: float
    actual_total: float
    predicted_total: float


class ForecastMetadata(BaseModel):
    algorithm: str
    model_version: str
    training_date: str
    history_start: str
    data_cutoff: str
    forecast_start: str
    forecast_end: str
    horizon_days: int
    features: int
    test_wape: float
    test_mae: float
    baseline_model: str
    baseline_test_wape: float
    interval_coverage_90: float
    candidates: list[CandidateResult]
    folds: list[BacktestFold]


class MonthlyForecast(BaseModel):
    month: str
    observed_revenue: float
    forecast_revenue: float
    days_observed: int
    days_forecast: int


class DailyBacktest(BaseModel):
    date: str
    actual: float
    predicted: float
    lower: float
    upper: float


class DailyForecast(BaseModel):
    date: str
    forecast: float
    lower: float
    upper: float


class FeatureImportance(BaseModel):
    feature: str
    importance_pct: float


class ForecastResponse(BaseModel):
    metadata: ForecastMetadata
    monthly: list[MonthlyForecast]
    daily_test: list[DailyBacktest]
    daily_forecast: list[DailyForecast]
    top_features: list[FeatureImportance]


class DriftFeature(BaseModel):
    feature: str
    train_mean: float
    recent_mean: float
    z_score: float


class DriftReport(BaseModel):
    status: Literal["healthy", "watch", "drifted", "unavailable"]
    message: str
    window_days: int
    window_end: str | None = None
    trained_through: str | None = None
    new_days_since_training: int = 0
    watch_threshold: float
    drift_threshold: float
    features_checked: int = 0
    features_watch: int = 0
    features_drifted: int = 0
    top_features: list[DriftFeature] = []
