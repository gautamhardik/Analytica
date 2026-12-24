"""Daily revenue features, shared by the trainer (ML/train_forecast.py) and the drift check.

The model is "direct": it predicts each future day straight from what was known on the
forecast origin, so predictions are never fed back in as if they were real sales. Only revenue
history and the calendar are used, because nothing else is known about future days.
"""

import math
from datetime import date
from typing import Any

import polars as pl

DAILY_SQL = """
    SELECT d.full_date AS date, SUM(f.total_sales_amount) AS revenue,
           COUNT(DISTINCT f.order_id) AS orders
    FROM fact_sales f JOIN dim_date d ON d.date_key = f.purchase_date_key
    GROUP BY d.full_date ORDER BY d.full_date
"""

LEVEL_WINDOW = 28
# The marketplace was still ramping up before this date.
HISTORY_START = date(2017, 1, 5)
# A day counts as fully recorded when it has this share of the median of the 28 days before it.
COMPLETE_DAY_SHARE = 0.7

ORIGIN_FEATURES = ["momentum_7", "momentum_14", "momentum_56", "last_day", "volatility"]
TARGET_FEATURES = [
    "horizon", "weekday_profile", "day_of_week", "day_of_month", "is_weekend", "is_holiday",
    "is_black_friday_week", "year_sin", "year_cos",
]
MODEL_FEATURES = ORIGIN_FEATURES + TARGET_FEATURES

# Fixed-date national holidays (month, day).
HOLIDAYS = [(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (12, 25)]


def daily_series(rows: list[dict[str, Any]]) -> pl.DataFrame:
    """Continuous daily revenue and orders; days without sales are zero."""
    df = pl.DataFrame({
        "date": [r["date"] for r in rows],
        "revenue": [float(r["revenue"]) for r in rows],
        "orders": [int(r["orders"]) for r in rows],
    }).sort("date")
    grid = pl.DataFrame({"date": pl.date_range(df["date"].min(), df["date"].max(), "1d", eager=True)})
    return grid.join(df, on="date", how="left").with_columns(pl.col("revenue", "orders").fill_null(0))


def complete_history(series: pl.DataFrame) -> pl.DataFrame:
    """Keep the days between the ramp-up and the point where data collection faded out.

    The last days of the dataset hold a shrinking fraction of the usual orders because later
    orders were never exported, not because demand fell.
    """
    before = pl.col("orders").shift(1).rolling_median(LEVEL_WINDOW)
    recorded = series.filter((pl.col("orders") > 0) & (pl.col("orders") >= COMPLETE_DAY_SHARE * before))
    if recorded.is_empty():
        return series.clear()
    return series.filter(pl.col("date").is_between(HISTORY_START, recorded["date"].max()))


def origin_features(series: pl.DataFrame) -> pl.DataFrame:
    """What is known at the end of each date. Values are ratios to ``level``, the trailing
    28-day mean, so a model trained on 2017 volumes still works at 2018 volumes."""
    revenue = pl.col("revenue")
    level = revenue.rolling_mean(LEVEL_WINDOW)
    return series.select(
        pl.col("date").alias("origin"),
        level.alias("level"),
        (revenue.rolling_mean(7) / level).alias("momentum_7"),
        (revenue.rolling_mean(14) / level).alias("momentum_14"),
        (revenue.rolling_mean(56) / level).alias("momentum_56"),
        (revenue / level).alias("last_day"),
        (revenue.rolling_std(LEVEL_WINDOW) / level).alias("volatility"),
        # Mean of the last four Mondays, Tuesdays, ... relative to the level.
        *[
            (pl.when(pl.col("date").dt.weekday() == d).then(revenue).otherwise(0.0).rolling_sum(LEVEL_WINDOW)
             / (LEVEL_WINDOW // 7) / level).alias(f"profile_{d}")
            for d in range(1, 8)
        ],
    ).drop_nulls()


def expand_horizons(origins: pl.DataFrame, horizon: int) -> pl.DataFrame:
    """One row per (origin, day ahead), with the calendar of the target day."""
    steps = pl.DataFrame({"horizon": range(1, horizon + 1)}, schema={"horizon": pl.Int32})
    target = pl.col("date")
    angle = 2 * math.pi * target.dt.ordinal_day() / 365.25
    df = origins.join(steps, how="cross").with_columns(
        (pl.col("origin") + pl.duration(days=pl.col("horizon"))).alias("date")
    )
    weekday = target.dt.weekday()
    profile = pl.when(weekday == 1).then(pl.col("profile_1"))
    for d in range(2, 8):
        profile = profile.when(weekday == d).then(pl.col(f"profile_{d}"))
    return df.with_columns(
        profile.alias("weekday_profile"),
        weekday.cast(pl.Int32).alias("day_of_week"),
        target.dt.day().cast(pl.Int32).alias("day_of_month"),
        (weekday >= 6).cast(pl.Int32).alias("is_weekend"),
        pl.any_horizontal(*[(target.dt.month() == m) & (target.dt.day() == d) for m, d in HOLIDAYS])
        .cast(pl.Int32).alias("is_holiday"),
        ((target.dt.month() == 11) & target.dt.day().is_between(22, 28)).cast(pl.Int32).alias("is_black_friday_week"),
        angle.sin().alias("year_sin"),
        angle.cos().alias("year_cos"),
    )
