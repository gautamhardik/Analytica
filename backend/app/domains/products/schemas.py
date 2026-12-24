from pydantic import BaseModel

from app.domains.executive.schemas import CategoryMetric
from app.shared.schemas import Insight, KPICard, Scope


class SellerMetric(BaseModel):
    seller_id: str
    seller_city: str
    seller_state: str
    orders_fulfilled: int
    items_sold: int
    total_revenue_generated: float


class ProductsResponse(BaseModel):
    scope: Scope
    kpis: dict[str, KPICard]
    categories: list[CategoryMetric]
    top_sellers: list[SellerMetric]
    insights: list[Insight]
