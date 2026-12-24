"""Feature drift: do the most recent days still look like the data the model was trained on?"""

import asyncio
import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import polars as pl

from app.core.cache import cache
from app.core.database import fetch_all
from app.domains.forecasting.schemas import DriftFeature, DriftReport
from app.ml.forecasting.features import DAILY_SQL, complete_history, daily_series, origin_features

STATS = Path(__file__).resolve().parents[2] / "ml" / "forecasting" / "feature_stats.json"

RECENT_WINDOW = 28
Z_WATCH = 2.0
Z_DRIFT = 3.0


@lru_cache
def _training_stats() -> dict[str, Any]:
    return json.loads(STATS.read_text(encoding="utf-8"))


def _unavailable(message: str) -> DriftReport:
    return DriftReport(status="unavailable", message=message, window_days=RECENT_WINDOW,
                       watch_threshold=Z_WATCH, drift_threshold=Z_DRIFT)


def compute_drift(rows: list[dict[str, Any]], stats: dict[str, Any]) -> DriftReport:
    """Compare the mean of each demand feature over the recent window with its training mean."""
    series = complete_history(daily_series(rows)) if rows else pl.DataFrame()
    recent = origin_features(series).tail(RECENT_WINDOW) if series.height else series
    if recent.height < RECENT_WINDOW:
        return _unavailable("Not enough daily sales to compare with the training data.")

    checked = []
    for name, train in stats["features"].items():
        mean = recent[name].mean()
        if mean is None or not train["std"]:
            continue
        checked.append(DriftFeature(
            feature=name, train_mean=round(train["mean"], 2), recent_mean=round(mean, 2),
            z_score=round((mean - train["mean"]) / train["std"], 2),
        ))
    checked.sort(key=lambda f: abs(f.z_score), reverse=True)
    n_watch = sum(abs(f.z_score) >= Z_WATCH for f in checked)
    n_drift = sum(abs(f.z_score) >= Z_DRIFT for f in checked)

    window_end: date = series["date"].max()
    trained_through = date.fromisoformat(stats["trained_through"])
    new_days = max((window_end - trained_through).days, 0)
    if n_drift:
        status, message = "drifted", "Recent sales differ strongly from the training data. Retrain the model."
    elif n_watch:
        status, message = "watch", "Some features are moving away from the training data."
    else:
        status, message = "healthy", "Recent sales look like the data the model was trained on."
    if not new_days:
        message += " There is no data newer than the training cutoff yet, so this only checks for a recent shift."
    return DriftReport(
        status=status, message=message, window_days=RECENT_WINDOW, window_end=str(window_end),
        trained_through=str(trained_through), new_days_since_training=new_days,
        watch_threshold=Z_WATCH, drift_threshold=Z_DRIFT, features_checked=len(checked),
        features_watch=n_watch, features_drifted=n_drift, top_features=checked[:8],
    )


async def get_drift() -> DriftReport:
    async def load() -> DriftReport:
        rows = await fetch_all(DAILY_SQL)
        return await asyncio.to_thread(compute_drift, rows, _training_stats())

    return await cache.get_or_load("drift", DriftReport, load)
