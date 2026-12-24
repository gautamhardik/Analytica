"""Rule-based insights. Every sentence states something the numbers show; no guessed causes."""

from app.domains.executive.schemas import CategoryMetric, CustomerSnapshot, MonthlyPoint, StateMetric
from app.shared.schemas import Insight
from app.shared.utils import format_currency, format_number, month_label

Growth = tuple[float | None, str | None]

CONCENTRATION_PCT = 40


def label(category: str) -> str:
    return category.replace("_", " ").title()


def _growth_insight(name: str, growth: Growth) -> Insight | None:
    change, period = growth
    if change is None:
        return None
    if abs(change) < 1:
        return Insight(title=f"{name} was flat ({change:+.1f}%)", detail=f"Comparing {period}.", severity="neutral")
    severity = "positive" if change > 0 else ("critical" if change <= -20 else "warning")
    verb = "grew" if change > 0 else "fell"
    return Insight(title=f"{name} {verb} {abs(change):.1f}% month over month", detail=f"Comparing {period}.",
                   severity=severity)


def executive_insights(
    revenue_growth: Growth, order_growth: Growth, states: list[StateMetric], snapshot: CustomerSnapshot,
    show_repeat_rate: bool,
) -> list[Insight]:
    insights = [i for i in (_growth_insight("Revenue", revenue_growth), _growth_insight("Order volume", order_growth))
                if i]
    if len(states) > 1:
        top = states[0]
        concentrated = top.revenue_share_pct > CONCENTRATION_PCT
        insights.append(Insight(
            title=f"{top.state_code} brings in {top.revenue_share_pct:.1f}% of revenue",
            detail=(f"The next largest state is {states[1].state_code} with {states[1].revenue_share_pct:.1f}%."),
            severity="warning" if concentrated else "neutral",
        ))
    if snapshot.total_customers and show_repeat_rate:
        insights.append(Insight(
            title=f"{snapshot.repeat_pct:.1f}% of customers bought more than once",
            detail=(f"{format_number(snapshot.repeat_customers)} of "
                    f"{format_number(snapshot.total_customers)} customers."),
            severity="warning" if snapshot.repeat_pct < 10 else "positive",
        ))
    return insights


def sales_insights(categories: list[CategoryMetric], trend: list[MonthlyPoint], growth: Growth) -> list[Insight]:
    insights = []
    if categories:
        top = categories[0]
        insights.append(Insight(
            title=f"{label(top.product_category)} is the largest category",
            detail=f"{format_currency(top.total_revenue)} from {format_number(top.total_orders)} orders "
                   f"({top.revenue_share_pct:.1f}% of revenue).",
            severity="positive",
        ))
    if len(categories) > 10:
        top10 = sum(c.revenue_share_pct for c in categories[:10])
        insights.append(Insight(
            title=f"Ten categories make up {top10:.0f}% of revenue",
            detail=f"The other {len(categories) - 10} categories share the remaining {100 - top10:.0f}%.",
            severity="neutral",
        ))
    peak = max((p for p in trend if p.complete), key=lambda p: p.total_revenue, default=None)
    if peak and peak.total_revenue:
        insights.append(Insight(
            title=f"{month_label(peak.order_month)} was the best month",
            detail=f"{format_currency(peak.total_revenue)} from {format_number(peak.total_orders)} orders.",
            severity="neutral",
        ))
    if growth_insight := _growth_insight("Revenue", growth):
        insights.append(growth_insight)
    return insights


def customer_insights(
    snapshot: CustomerSnapshot, avg_spend: float, top_tier_share: float | None, show_repeat_rate: bool
) -> list[Insight]:
    if not snapshot.total_customers:
        return []
    insights = []
    if show_repeat_rate:
        insights.append(Insight(
            title=f"{snapshot.repeat_pct:.1f}% repeat purchase rate",
            detail=f"{format_number(snapshot.one_time_customers)} customers have ordered only once in this view.",
            severity="warning" if snapshot.repeat_pct < 10 else "positive",
        ))
    insights.append(
        Insight(title=f"Customers spend {format_currency(avg_spend)} on average",
                detail="Total spend per customer in this view, including freight.", severity="neutral"))
    if top_tier_share:
        insights.append(Insight(
            title=f"Customers above R$ 1,000 bring in {top_tier_share:.1f}% of revenue",
            detail="Share of revenue from the highest spending tier.", severity="neutral",
        ))
    return insights


def product_insights(categories: list[CategoryMetric]) -> list[Insight]:
    if not categories:
        return []
    top = categories[0]
    insights = [Insight(
        title=f"{label(top.product_category)} leads with {top.revenue_share_pct:.1f}% of revenue",
        detail=f"{format_number(top.total_items_sold)} items at an average price of "
               f"{format_currency(top.average_item_price)}.",
        severity="positive",
    )]
    small = [c for c in categories if c.revenue_share_pct < 0.1]
    if small and len(categories) > 10:
        insights.append(Insight(
            title=f"{len(small)} categories each bring in under 0.1% of revenue",
            detail=f"The smallest is {label(categories[-1].product_category)} "
                   f"({format_currency(categories[-1].total_revenue)}).",
            severity="neutral",
        ))
    return insights


def geography_insights(states: list[StateMetric]) -> list[Insight]:
    if not states:
        return []
    top = states[0]
    insights = [Insight(
        title=f"{top.state_code} leads with {format_currency(top.total_revenue)}",
        detail=f"{top.revenue_share_pct:.1f}% of revenue from {format_number(top.total_orders)} orders.",
        severity="warning" if top.revenue_share_pct > CONCENTRATION_PCT else "positive",
    )]
    sizeable = [s for s in states if s.total_orders >= 100 and s.total_revenue > 0]
    if len(sizeable) > 1:
        dearest = max(sizeable, key=lambda s: s.total_freight_cost / s.total_revenue)
        insights.append(Insight(
            title=f"Freight weighs most in {dearest.state_code}",
            detail=f"It is {dearest.total_freight_cost / dearest.total_revenue * 100:.1f}% of what customers pay there "
                   f"(states with at least 100 orders).",
            severity="neutral",
        ))
    return insights
