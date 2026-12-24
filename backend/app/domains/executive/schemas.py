from pydantic import BaseModel

from app.shared.schemas import Insight, KPICard, Scope


class MonthlyPoint(BaseModel):
    order_month: str
    total_revenue: float
    total_orders: int
    total_customers: int
    average_order_value: float
    complete: bool


class CategoryMetric(BaseModel):
    product_category: str
    total_revenue: float
    total_orders: int
    total_items_sold: int
    average_item_price: float
    revenue_share_pct: float


class StateMetric(BaseModel):
    state_code: str
    total_revenue: float
    total_orders: int
    total_customers: int
    total_freight_cost: float
    revenue_share_pct: float


class CustomerSnapshot(BaseModel):
    total_customers: int
    repeat_customers: int
    one_time_customers: int
    repeat_pct: float


class ExecutiveResponse(BaseModel):
    scope: Scope
    kpis: dict[str, KPICard]
    monthly_trend: list[MonthlyPoint]
    top_categories: list[CategoryMetric]
    top_states: list[StateMetric]
    customer_snapshot: CustomerSnapshot
    insights: list[Insight]
