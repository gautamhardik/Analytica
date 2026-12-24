"""Response models shared by every domain."""

from typing import Literal

from pydantic import BaseModel, Field

from app.shared.filters import Filters

Severity = Literal["positive", "neutral", "warning", "critical"]
Trend = Literal["up", "down", "neutral"]


class APIResponse[T](BaseModel):
    success: bool = True
    data: T
    message: str = "OK"


class Insight(BaseModel):
    title: str
    detail: str
    severity: Severity


class KPICard(BaseModel):
    label: str
    value: float
    formatted: str
    change_pct: float | None = None
    change_label: str | None = Field(None, description="Which periods change_pct compares")
    trend: Trend = "neutral"


class Scope(BaseModel):
    """Which filters shaped a response, and which were sent but do not apply to it."""

    applied: dict[str, str] = {}
    ignored: list[str] = []

    @classmethod
    def of(cls, filters: Filters, *ignored: str) -> "Scope":
        active = filters.active
        return cls(
            applied={k: v for k, v in active.items() if k not in ignored},
            ignored=[k for k in active if k in ignored],
        )
