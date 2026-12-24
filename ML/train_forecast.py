"""Train, backtest and export the revenue forecast.

    python -m ML.train_forecast

Method
  * Direct multi-horizon regression on revenue / trailing 28-day mean (see features.py).
  * Candidates are compared with two simple baselines on three validation windows. The best one
    on validation is deployed, even if that is a baseline.
  * Accuracy is then measured once on three later test windows of the same length as the real
    forecast. Each window is predicted only from data before it starts.
  * Intervals span the 5th-95th percentile of relative errors in the worst earlier window; their
    coverage is measured on the test windows.
"""

import json
import sys
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import polars as pl
from lightgbm import LGBMRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.inspection import permutation_importance
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ml.forecasting.features import (  # noqa: E402
    DAILY_SQL,
    MODEL_FEATURES,
    ORIGIN_FEATURES,
    complete_history,
    daily_series,
    expand_horizons,
    origin_features,
)
from ETL.config import get_db_engine  # noqa: E402

SEED = 42
MODEL_VERSION = "2.0"
OUT = ROOT / "backend" / "app" / "ml" / "forecasting"
VALIDATION_FOLDS = 3
TEST_FOLDS = 3
# Black Friday 2017 sold about five times a normal day. Cap it so one day does not steer the fit.
MAX_RATIO = 2.5

Predictor = Callable[[pl.DataFrame, pl.DataFrame], np.ndarray]


def horizon_to_month_end(cutoff: date) -> int:
    """Forecast to the end of the month after the cutoff, so the last month shown is whole."""
    first_next = (cutoff.replace(day=1) + timedelta(days=32)).replace(day=1)
    end = (first_next + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return (end - cutoff).days


def training_rows(series: pl.DataFrame, horizon: int) -> pl.DataFrame:
    """Every (origin, day ahead) pair whose target day is inside ``series``."""
    actual = series.select("date", pl.col("revenue").alias("actual"))
    rows = expand_horizons(origin_features(series), horizon).join(actual, on="date", how="inner")
    return rows.with_columns((pl.col("actual") / pl.col("level")).clip(0, MAX_RATIO).alias("target"))


def model_predictor(model: LGBMRegressor | RandomForestRegressor, horizon: int) -> Predictor:
    def predict(history: pl.DataFrame, future: pl.DataFrame) -> np.ndarray:
        rows = training_rows(history, horizon)
        model.fit(rows.select(MODEL_FEATURES).to_numpy(), rows["target"].to_numpy())
        return np.clip(model.predict(future.select(MODEL_FEATURES).to_numpy()), 0, None) * future["level"].to_numpy()
    predict.model = model
    return predict


def seasonal_naive(history: pl.DataFrame, future: pl.DataFrame) -> np.ndarray:
    """Repeat the last observed week."""
    last_week = history["revenue"].to_numpy()[-7:]
    return np.array([last_week[(h - 1) % 7] for h in future["horizon"]])


def weekday_average(_: pl.DataFrame, future: pl.DataFrame) -> np.ndarray:
    """Average of the last four matching weekdays."""
    return (future["weekday_profile"] * future["level"]).to_numpy()


def candidates(horizon: int) -> dict[str, Predictor]:
    return {
        "Seasonal naive (last week)": seasonal_naive,
        "4-week weekday average": weekday_average,
        "LightGBM": model_predictor(LGBMRegressor(
            n_estimators=250, learning_rate=0.03, num_leaves=8, min_child_samples=80, subsample=0.8,
            subsample_freq=1, colsample_bytree=0.8, reg_lambda=5.0, random_state=SEED, verbose=-1, n_jobs=4), horizon),
        "Random Forest": model_predictor(RandomForestRegressor(
            n_estimators=200, max_depth=8, min_samples_leaf=40, max_features=0.5, random_state=SEED, n_jobs=4),
            horizon),
    }


def split_folds(series: pl.DataFrame, horizon: int, count: int) -> list[tuple[pl.DataFrame, pl.DataFrame]]:
    """The last ``count`` non-overlapping (history, actual) windows, oldest first."""
    folds = []
    for i in range(count, 0, -1):
        cut = series.height - i * horizon
        folds.append((series.head(cut), series.slice(cut, horizon)))
    return folds


def future_rows(history: pl.DataFrame, horizon: int) -> pl.DataFrame:
    return expand_horizons(origin_features(history).tail(1), horizon)


def backtest(predict: Predictor, folds: list[tuple[pl.DataFrame, pl.DataFrame]], horizon: int) -> list[pl.DataFrame]:
    return [
        actual.select("date", pl.col("revenue").alias("actual")).with_columns(
            pl.Series("predicted", predict(history, future_rows(history, horizon))))
        for history, actual in folds
    ]


def wape(df: pl.DataFrame) -> float:
    """Total absolute error as a percentage of total revenue."""
    return float((df["actual"] - df["predicted"]).abs().sum() / df["actual"].sum() * 100)


def mae(df: pl.DataFrame) -> float:
    return float((df["actual"] - df["predicted"]).abs().mean())


def relative_error_band(windows: list[pl.DataFrame]) -> tuple[float, float]:
    """Lowest 5th and highest 95th percentile of actual / predicted over the windows.

    Errors within one window share the same level error, so pooling all days would make the
    band too narrow; taking the worst window keeps it honest.
    """
    ratios = [w["actual"] / w["predicted"] for w in windows]
    return min(r.quantile(0.05, "linear") for r in ratios), max(r.quantile(0.95, "linear") for r in ratios)


def load_daily() -> pl.DataFrame:
    with get_db_engine().connect() as conn:
        rows = [dict(r) for r in conn.execute(text(DAILY_SQL)).mappings()]
    return complete_history(daily_series(rows))


def train(series: pl.DataFrame) -> dict[str, dict | list]:
    cutoff: date = series["date"].max()
    horizon = horizon_to_month_end(cutoff)
    folds = split_folds(series, horizon, VALIDATION_FOLDS + TEST_FOLDS)
    validation, test = folds[:VALIDATION_FOLDS], folds[VALIDATION_FOLDS:]

    results, val_frames, test_frames = [], {}, {}
    models = candidates(horizon)
    for name, predict in models.items():
        val_frames[name] = backtest(predict, validation, horizon)
        test_frames[name] = backtest(predict, test, horizon)
        tested = pl.concat(test_frames[name])
        results.append({"model": name, "validation_wape": round(wape(pl.concat(val_frames[name])), 2),
                        "test_wape": round(wape(tested), 2), "test_mae": round(mae(tested), 2)})
        print(f"  {name:<28} validation WAPE {results[-1]['validation_wape']:6.2f}%"
              f"   test WAPE {results[-1]['test_wape']:6.2f}%")

    results.sort(key=lambda r: r["validation_wape"])
    champion = results[0]
    baseline = min((r for r in results if models[r["model"]] in (seasonal_naive, weekday_average)),
                   key=lambda r: r["validation_wape"])
    print(f"Deploying {champion['model']} (chosen on validation)")

    # Each test window gets the band its earlier windows would have given it.
    seen, banded = list(val_frames[champion["model"]]), []
    for frame in test_frames[champion["model"]]:
        low, high = relative_error_band(seen)
        banded.append(frame.with_columns((pl.col("predicted") * low).alias("lower"),
                                         (pl.col("predicted") * high).alias("upper")))
        seen.append(frame)
    tested = pl.concat(banded)
    coverage = float(tested.select(pl.col("actual").is_between("lower", "upper").mean()).item())

    # The shipped interval uses every backtested day, validation and test.
    low, high = relative_error_band(seen)
    future = future_rows(series, horizon)
    prediction = models[champion["model"]](series, future)
    daily = future.select("date").with_columns(pl.Series("forecast", prediction)).with_columns(
        (pl.col("forecast") * low).alias("lower"), (pl.col("forecast") * high).alias("upper"))

    month = pl.col("date").dt.strftime("%Y-%m").alias("month")
    observed = series.group_by(month).agg(pl.col("revenue").sum().alias("observed_revenue"),
                                          pl.len().alias("days_observed"))
    predicted = daily.group_by(month).agg(pl.col("forecast").sum().alias("forecast_revenue"),
                                          pl.len().alias("days_forecast"))
    monthly = observed.join(predicted, on="month", how="full", coalesce=True).fill_null(0).sort("month")

    metadata = {
        "algorithm": champion["model"], "model_version": MODEL_VERSION, "training_date": str(date.today()),
        "history_start": str(series["date"].min()), "data_cutoff": str(cutoff),
        "forecast_start": str(daily["date"].min()), "forecast_end": str(daily["date"].max()),
        "horizon_days": horizon, "features": len(MODEL_FEATURES),
        "test_wape": champion["test_wape"], "test_mae": champion["test_mae"],
        "baseline_model": baseline["model"], "baseline_test_wape": baseline["test_wape"],
        "interval_coverage_90": round(coverage, 3), "candidates": results,
        "folds": [
            {"start": str(f["date"].min()), "end": str(f["date"].max()), "wape": round(wape(f), 2),
             "mae": round(mae(f), 2), "actual_total": round(f["actual"].sum(), 2),
             "predicted_total": round(f["predicted"].sum(), 2)}
            for f in test_frames[champion["model"]]
        ],
    }
    return {
        "metadata": metadata,
        "monthly": _records(monthly.select("month", "observed_revenue", "forecast_revenue", "days_observed",
                                           "days_forecast")),
        "daily_test": _records(tested),
        "daily_forecast": _records(daily),
        "top_features": importance(models[champion["model"]], series, folds[-1], horizon),
    }


def importance(
    predict: Predictor, series: pl.DataFrame, fold: tuple[pl.DataFrame, pl.DataFrame], horizon: int
) -> list[dict]:
    """Permutation importance of the deployed model on days it was not trained on.

    Empty when a baseline is deployed: a baseline has no features to rank.
    """
    model = getattr(predict, "model", None)
    if model is None:
        return []
    history, _ = fold
    train_set = training_rows(history, horizon)
    held_out = training_rows(series, horizon).filter(pl.col("origin") >= history["date"].max())
    model.fit(train_set.select(MODEL_FEATURES).to_numpy(), train_set["target"].to_numpy())
    result = permutation_importance(
        model, held_out.select(MODEL_FEATURES).to_numpy(), held_out["target"].to_numpy(),
        n_repeats=10, random_state=SEED, scoring="neg_mean_absolute_error")
    gains = np.clip(result.importances_mean, 0, None)
    share = gains / gains.sum() * 100 if gains.sum() else gains
    ranked = sorted(zip(MODEL_FEATURES, share, strict=True), key=lambda x: x[1], reverse=True)
    return [{"feature": f, "importance_pct": round(float(s), 2)} for f, s in ranked if s > 0][:10]


def _records(df: pl.DataFrame) -> list[dict]:
    return [
        {k: (str(v) if isinstance(v, date) else round(v, 2) if isinstance(v, float) else v) for k, v in row.items()}
        for row in df.iter_rows(named=True)
    ]


def feature_stats(series: pl.DataFrame) -> dict:
    """Mean and spread of the origin features over the training period, for the drift check."""
    features = origin_features(series)
    return {
        "trained_through": str(series["date"].max()), "rows": features.height,
        "features": {name: {"mean": features[name].mean(), "std": features[name].std()} for name in ORIGIN_FEATURES},
    }


def main() -> None:
    series = load_daily()
    print(f"{series.height} complete days, {series['date'].min()} to {series['date'].max()}")
    artifact = train(series)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "forecast.json").write_text(json.dumps(artifact, indent=1), encoding="utf-8")
    (OUT / "feature_stats.json").write_text(json.dumps(feature_stats(series), indent=1), encoding="utf-8")
    m = artifact["metadata"]
    print(f"Test WAPE {m['test_wape']}% (baseline {m['baseline_test_wape']}%), "
          f"interval coverage {m['interval_coverage_90']:.0%}")
    for row in artifact["monthly"][-3:]:
        print("  ", row)


if __name__ == "__main__":
    main()
