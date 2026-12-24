"""Formatting and growth helpers."""

from datetime import date
from typing import Any

from app.shared.queries import Calendar
from app.shared.schemas import KPICard, Trend


def format_currency(value: float) -> str:
    """Brazilian reais with English separators, abbreviated above ten thousand."""
    if abs(value) >= 1_000_000:
        text = f"{value / 1_000_000:,.2f}M"
    elif abs(value) >= 10_000:
        text = f"{value / 1_000:,.1f}K"
    else:
        text = f"{value:,.2f}"
    return f"R$ {text}"


def format_number(value: int) -> str:
    return f"{value:,}"


def month_label(month: str) -> str:
    """2017-11 -> Nov 2017"""
    return date.fromisoformat(f"{month}-01").strftime("%b %Y")


def growth_pct(current: float, previous: float) -> float | None:
    return round((current - previous) / previous * 100, 2) if previous else None


def share_pct(part: float, whole: float) -> float:
    return round(part / whole * 100, 2) if whole else 0.0


def trend_of(change: float | None) -> Trend:
    if not change:
        return "neutral"
    return "up" if change > 0 else "down"


def monthly_growth(
    months: list[dict[str, Any]], calendar: Calendar, selected: str | None, measure: str
) -> tuple[float | None, str | None]:
    """Growth of ``measure`` between the two most recent complete months (or up to ``selected``)."""
    pair = calendar.comparison(selected)
    if pair is None:
        return None, None
    values = {m["month"]: float(m[measure]) for m in months}
    current, previous = pair
    change = growth_pct(values.get(current, 0.0), values.get(previous, 0.0))
    return change, (f"{month_label(current)} vs {month_label(previous)}" if change is not None else None)


def money_card(label: str, value: float, change: tuple[float | None, str | None] = (None, None)) -> KPICard:
    return KPICard(label=label, value=round(value, 2), formatted=format_currency(value),
                   change_pct=change[0], change_label=change[1], trend=trend_of(change[0]))


def count_card(label: str, value: int, change: tuple[float | None, str | None] = (None, None)) -> KPICard:
    return KPICard(label=label, value=value, formatted=format_number(value),
                   change_pct=change[0], change_label=change[1], trend=trend_of(change[0]))
