from pydantic import BaseModel

from app.domains.executive.schemas import CategoryMetric, MonthlyPoint, StateMetric
from app.shared.schemas import Insight, KPICard, Scope


class SalesResponse(BaseModel):
    scope: Scope
    kpis: dict[str, KPICard]
    monthly_trend: list[MonthlyPoint]
    categories: list[CategoryMetric]
    sales_by_state: list[StateMetric]
    insights: list[Insight]
