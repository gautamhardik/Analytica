from pydantic import BaseModel

from app.domains.executive.schemas import CustomerSnapshot
from app.shared.schemas import Insight, KPICard, Scope


class SpendingTier(BaseModel):
    tier: str
    customer_count: int
    tier_revenue: float
    avg_spend: float


class TopCustomer(BaseModel):
    customer_unique_id: str
    lifetime_revenue: float
    total_orders: int
    total_items_purchased: int
    average_order_value: float
    is_repeat_customer: bool


class CustomersResponse(BaseModel):
    scope: Scope
    kpis: dict[str, KPICard]
    snapshot: CustomerSnapshot
    spending_tiers: list[SpendingTier]
    top_customers: list[TopCustomer]
    insights: list[Insight]


class ReconciliationCell(BaseModel):
    rule_segment: str
    persona: str
    customer_count: int
    avg_confidence: float | None
    avg_lifetime_revenue: float
    avg_orders: float
    rule_share_within_persona: float
    persona_share_within_rule: float


class ReconciliationResponse(BaseModel):
    """Rule-based segments (new / repeat / vip) crossed with the ML personas."""

    matrix: list[ReconciliationCell]
    personas: list[str]
    segment_totals: dict[str, int]
    overall_agreement: float


class CustomerProfile(BaseModel):
    customer_unique_id: str
    segment: str
    persona: str | None
    cluster_id: int | None
    confidence_score: float | None
    total_revenue: float
    total_orders: int
    last_order_date: str
    purchased_categories: list[str]
