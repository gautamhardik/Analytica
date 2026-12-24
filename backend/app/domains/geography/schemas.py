from pydantic import BaseModel

from app.domains.executive.schemas import StateMetric
from app.shared.schemas import Insight, KPICard, Scope


class GeographyResponse(BaseModel):
    scope: Scope
    kpis: dict[str, KPICard]
    states: list[StateMetric]
    insights: list[Insight]
