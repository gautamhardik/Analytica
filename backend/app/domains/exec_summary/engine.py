"""Rule-based executive report: fixed templates filled with measured values.

No language model is involved. Sections marked ``platform_wide`` come from the ML artifacts,
which are not affected by the dashboard filters.
"""

from datetime import UTC, datetime

from app.domains.customers.schemas import CustomersResponse
from app.domains.exec_summary.schemas import ExecutiveReport, ReportSection, Sentiment
from app.domains.executive.schemas import ExecutiveResponse
from app.domains.forecasting.schemas import ForecastResponse
from app.domains.insights.engine import CONCENTRATION_PCT, label
from app.domains.segmentation.schemas import SegmentationResponse
from app.shared.filters import Filters
from app.shared.queries import INACTIVE_DAYS, Row
from app.shared.schemas import Scope
from app.shared.utils import format_currency, format_number, month_label, share_pct


def _growth_sentiment(change: float | None) -> Sentiment:
    if change is None or abs(change) < 5:
        return "neutral"
    return "positive" if change > 0 else "warning"


def _revenue(data: ExecutiveResponse) -> ReportSection:
    revenue, orders, aov = (data.kpis[k] for k in ("total_revenue", "total_orders", "average_order_value"))
    parts = [f"{revenue.formatted} from {orders.formatted} orders, {aov.formatted} per order."]
    if revenue.change_pct is not None:
        parts.append(f"Revenue moved {revenue.change_pct:+.1f}% and orders {orders.change_pct or 0:+.1f}% "
                     f"({revenue.change_label}).")
    peak = max((p for p in data.monthly_trend if p.complete), key=lambda p: p.total_revenue, default=None)
    if peak and peak.total_revenue:
        parts.append(f"The best month was {month_label(peak.order_month)} with {format_currency(peak.total_revenue)}.")
    return ReportSection(
        title="Revenue Performance", summary=" ".join(parts), sentiment=_growth_sentiment(revenue.change_pct),
        metrics=[revenue.formatted, f"{orders.formatted} orders", f"{aov.formatted} AOV"],
        recommendation="Compare the latest month by category and state to see where the change came from.",
    )


def _customers(data: CustomersResponse, inactive: Row, repeat_rate_is_meaningful: bool) -> ReportSection:
    s = data.snapshot
    inactive_pct = share_pct(int(inactive["inactive"]), int(inactive["customers"]))
    return ReportSection(
        title="Customer Health",
        summary=(f"{format_number(s.repeat_customers)} of {format_number(s.total_customers)} customers "
                 f"({s.repeat_pct:.1f}%) bought more than once in this view. Across the platform, "
                 f"{inactive_pct:.1f}% have not ordered in the last {INACTIVE_DAYS} days of data."),
        sentiment=("neutral" if not repeat_rate_is_meaningful else "warning" if s.repeat_pct < 10 else "positive"),
        metrics=[f"{format_number(s.total_customers)} customers", f"{s.repeat_pct:.1f}% repeat",
                 f"{data.kpis['avg_lifetime_spend'].formatted} per customer"],
        recommendation=("Test a second-purchase offer: most customers order once, so small gains here add up."
                        if repeat_rate_is_meaningful else
                        "Clear the month and segment filters to judge how many customers come back."),
    )


def _products(data: ExecutiveResponse) -> ReportSection | None:
    if not data.top_categories:
        return None
    top = data.top_categories[0]
    names = ", ".join(label(c.product_category) for c in data.top_categories[:3])
    return ReportSection(
        title="Product Performance",
        summary=(f"{label(top.product_category)} leads with {format_currency(top.total_revenue)} "
                 f"({top.revenue_share_pct:.1f}% of revenue). Top categories: {names}."),
        sentiment="warning" if top.revenue_share_pct > CONCENTRATION_PCT else "positive",
        metrics=[f"{top.revenue_share_pct:.1f}% share", f"{format_number(top.total_orders)} orders"],
        recommendation=f"Protect availability and delivery times in {label(top.product_category)}.",
    )


def _geography(data: ExecutiveResponse) -> ReportSection | None:
    if not data.top_states:
        return None
    top = data.top_states[0]
    freight = share_pct(top.total_freight_cost, top.total_revenue)
    return ReportSection(
        title="Geographic Distribution",
        summary=(f"{top.state_code} brings in {format_currency(top.total_revenue)} ({top.revenue_share_pct:.1f}% of "
                 f"revenue); freight is {freight:.1f}% of that."),
        sentiment="warning" if top.revenue_share_pct > CONCENTRATION_PCT else "neutral",
        metrics=[f"{top.state_code} leads", f"{top.revenue_share_pct:.1f}% share"],
        recommendation="Check freight cost before expanding in distant states, where it weighs more on the price.",
    )


def _segmentation(data: SegmentationResponse) -> ReportSection:
    m = data.metadata
    top = max(data.personas, key=lambda p: p.total_revenue)
    separation = "strong" if m.silhouette_score >= 0.5 else "moderate" if m.silhouette_score >= 0.25 else "weak"
    return ReportSection(
        title="Customer Segmentation (ML)", platform_wide=True,
        summary=(f"K-Means finds {m.clusters} personas with {separation} separation (silhouette "
                 f"{m.silhouette_score:.2f}). {top.persona} bring in {top.revenue_share_pct:.1f}% of revenue from "
                 f"{top.customer_share_pct:.1f}% of customers."),
        sentiment="neutral" if m.silhouette_score >= 0.25 else "warning",
        metrics=[f"{m.clusters} personas", f"Silhouette {m.silhouette_score:.2f}"],
        recommendation=top.recommended_action,
    )


def _forecast(data: ForecastResponse) -> ReportSection:
    m = data.metadata
    total = sum(d.forecast for d in data.daily_forecast)
    if m.algorithm == m.baseline_model:
        rival = min((c for c in m.candidates if c.model != m.baseline_model), key=lambda c: c.validation_wape)
        comparison = f"No model tested did better; {rival.model} reached {rival.test_wape:.1f}%."
    else:
        comparison = f"The simple baseline, {m.baseline_model}, reached {m.baseline_test_wape:.1f}%."
    return ReportSection(
        title="Revenue Forecast", platform_wide=True,
        summary=(f"{m.algorithm} projects {format_currency(total)} from {m.forecast_start} to {m.forecast_end}. "
                 f"In backtests over the same {m.horizon_days}-day horizon the daily error was {m.test_wape:.1f}% of "
                 f"revenue. {comparison}"),
        sentiment="neutral",
        metrics=[f"{m.test_wape:.1f}% daily error", f"{m.interval_coverage_90 * 100:.0f}% interval coverage"],
        recommendation="Plan against the forecast range rather than the single number.",
    )


def build_executive_report(
    filters: Filters, executive: ExecutiveResponse, customers: CustomersResponse, inactive: Row,
    segmentation: SegmentationResponse, forecast: ForecastResponse,
) -> ExecutiveReport:
    scope = Scope.of(filters)
    generated_at = datetime.now(UTC).isoformat(timespec="seconds")
    if not executive.kpis["total_orders"].value:
        return ExecutiveReport(
            scope=scope, generated_at=generated_at, overall_sentiment="neutral",
            executive_summary="There are no sales for these filters.", sections=[], key_risks=[], opportunities=[],
        )

    candidates = [
        _revenue(executive), _customers(customers, inactive, filters.repeat_rate_is_meaningful),
        _products(executive), _geography(executive), _segmentation(segmentation), _forecast(forecast),
    ]
    revenue, repeat_pct = executive.kpis["total_revenue"], customers.snapshot.repeat_pct
    risks, opportunities = [], []
    # A filter on state or category makes a 100% share meaningless as a risk.
    for name, leader, filtered in (
        ("state", executive.top_states[0] if executive.top_states else None, filters.state),
        ("category", executive.top_categories[0] if executive.top_categories else None, filters.category),
    ):
        if leader and not filtered and leader.revenue_share_pct > CONCENTRATION_PCT:
            title = leader.state_code if name == "state" else label(leader.product_category)
            risks.append(f"One {name}, {title}, brings in {leader.revenue_share_pct:.1f}% of revenue.")
    if revenue.change_pct is not None and revenue.change_pct <= -5:
        risks.append(f"Revenue fell {abs(revenue.change_pct):.1f}% ({revenue.change_label}).")
    if filters.repeat_rate_is_meaningful and repeat_pct < 10:
        risks.append(f"Only {repeat_pct:.1f}% of customers come back for a second order.")

    top_tier = customers.spending_tiers[-1] if customers.spending_tiers else None
    if top_tier and top_tier.tier.endswith("+"):
        opportunities.append(f"{format_number(top_tier.customer_count)} customers spent over R$ 1,000 each, "
                             f"{format_currency(top_tier.tier_revenue)} in total.")
    if revenue.change_pct is not None and revenue.change_pct >= 5:
        opportunities.append(f"Revenue grew {revenue.change_pct:.1f}% ({revenue.change_label}).")
    if len(executive.top_categories) > 1:
        second = executive.top_categories[1]
        opportunities.append(f"{label(second.product_category)} is the second category at "
                             f"{second.revenue_share_pct:.1f}% of revenue.")

    summary = (f"This view covers {revenue.formatted} in revenue from "
               f"{executive.kpis['total_orders'].formatted} orders by "
               f"{executive.kpis['total_customers'].formatted} customers.")
    if revenue.change_pct is not None:
        summary += f" Revenue moved {revenue.change_pct:+.1f}% month over month ({revenue.change_label})."
    return ExecutiveReport(
        scope=scope, generated_at=generated_at, executive_summary=summary,
        sections=[s for s in candidates if s], key_risks=risks, opportunities=opportunities,
        overall_sentiment=_growth_sentiment(revenue.change_pct),
    )
