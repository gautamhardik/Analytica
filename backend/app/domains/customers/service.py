"""Customer analytics, the rule-vs-ML reconciliation and single-customer lookup."""

import asyncio
from collections import defaultdict

from app.core.cache import cache
from app.core.database import fetch_all, fetch_one
from app.domains.customers.schemas import (
    CustomerProfile,
    CustomersResponse,
    ReconciliationCell,
    ReconciliationResponse,
    SpendingTier,
    TopCustomer,
)
from app.domains.insights.engine import customer_insights
from app.shared import queries
from app.shared.builders import customer_snapshot
from app.shared.filters import Filters
from app.shared.schemas import KPICard, Scope
from app.shared.utils import count_card, money_card, share_pct

TOP_CUSTOMERS = 20


async def get_customer_analytics(filters: Filters) -> CustomersResponse:
    async def load() -> CustomersResponse:
        stats, tiers, top = await asyncio.gather(
            queries.customer_stats(filters), queries.spending_tiers(filters),
            queries.top_customers(filters, TOP_CUSTOMERS),
        )
        snapshot = customer_snapshot(stats)
        avg_spend, avg_orders = float(stats["avg_spend"]), float(stats["avg_orders"])
        revenue = sum(float(t["revenue"]) for t in tiers)
        top_tier = next((float(t["revenue"]) for t in tiers if t["tier"] == queries.SPENDING_TIERS[-1][1]), 0.0)
        return CustomersResponse(
            scope=Scope.of(filters),
            kpis={
                "total_customers": count_card("Total Customers", snapshot.total_customers),
                "repeat_customers": count_card("Repeat Customers", snapshot.repeat_customers),
                "avg_lifetime_spend": money_card("Avg Spend / Customer", avg_spend),
                "avg_orders_per_customer": KPICard(
                    label="Avg Orders / Customer", value=round(avg_orders, 3),
                    formatted=f"{avg_orders:.2f}",
                ),
            },
            snapshot=snapshot,
            spending_tiers=[
                SpendingTier(tier=t["tier"], customer_count=int(t["customers"]), tier_revenue=float(t["revenue"]),
                             avg_spend=round(float(t["avg_spend"]), 2))
                for t in tiers
            ],
            top_customers=[
                TopCustomer(
                    customer_unique_id=c["customer_unique_id"], lifetime_revenue=float(c["spend"]),
                    total_orders=int(c["orders"]), total_items_purchased=int(c["items"]),
                    average_order_value=round(float(c["spend"]) / int(c["orders"]), 2),
                    is_repeat_customer=int(c["orders"]) > 1,
                )
                for c in top
            ],
            insights=customer_insights(
                snapshot, avg_spend, share_pct(top_tier, revenue), filters.repeat_rate_is_meaningful),
        )

    return await cache.get_or_load(filters.cache_key("customers"), CustomersResponse, load)


async def get_segment_reconciliation() -> ReconciliationResponse:
    async def load() -> ReconciliationResponse:
        rows = await fetch_all(
            "SELECT r.segment, COALESCE(m.persona, 'Unassigned') AS persona, COUNT(*) AS customers,"
            " AVG(m.confidence_score) AS confidence, AVG(r.lifetime_revenue) AS spend, AVG(r.order_count) AS orders"
            " FROM reporting_filter_customer_orders r"
            " LEFT JOIN customer_segment_ml m USING (customer_unique_id)"
            " GROUP BY r.segment, COALESCE(m.persona, 'Unassigned')"
            " ORDER BY FIELD(r.segment, 'new', 'repeat', 'vip'), customers DESC"
        )
        persona_totals: dict[str, int] = defaultdict(int)
        segment_totals: dict[str, int] = defaultdict(int)
        largest: dict[str, int] = defaultdict(int)
        for r in rows:
            persona_totals[r["persona"]] += r["customers"]
            segment_totals[r["segment"]] += r["customers"]
            largest[r["persona"]] = max(largest[r["persona"]], r["customers"])
        return ReconciliationResponse(
            matrix=[
                ReconciliationCell(
                    rule_segment=r["segment"], persona=r["persona"], customer_count=r["customers"],
                    avg_confidence=round(r["confidence"], 4) if r["confidence"] is not None else None,
                    avg_lifetime_revenue=round(float(r["spend"]), 2), avg_orders=round(float(r["orders"]), 2),
                    rule_share_within_persona=share_pct(r["customers"], persona_totals[r["persona"]]),
                    persona_share_within_rule=share_pct(r["customers"], segment_totals[r["segment"]]),
                )
                for r in rows
            ],
            personas=sorted(persona_totals, key=persona_totals.__getitem__, reverse=True),
            segment_totals=dict(segment_totals),
            # Customers whose segment is the most common one within their persona.
            overall_agreement=share_pct(sum(largest.values()), sum(persona_totals.values())),
        )

    return await cache.get_or_load("reconciliation", ReconciliationResponse, load)


async def get_customer_profile(customer_id: str) -> CustomerProfile | None:
    row, categories = await asyncio.gather(
        fetch_one(
            "SELECT r.*, m.persona, m.cluster_id, m.confidence_score FROM reporting_filter_customer_orders r"
            " LEFT JOIN customer_segment_ml m USING (customer_unique_id) WHERE r.customer_unique_id = :id",
            {"id": customer_id}),
        fetch_all(
            "SELECT DISTINCT product_category_name_english AS category FROM fact_sales_denormalized"
            " WHERE customer_unique_id = :id ORDER BY category", {"id": customer_id}),
    )
    if row is None:
        return None
    return CustomerProfile(
        customer_unique_id=row["customer_unique_id"], segment=row["segment"], persona=row["persona"],
        cluster_id=row["cluster_id"], confidence_score=row["confidence_score"],
        total_revenue=float(row["lifetime_revenue"]), total_orders=row["order_count"],
        last_order_date=str(row["last_order_date"]), purchased_categories=[c["category"] for c in categories],
    )
