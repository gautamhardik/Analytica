"""Product and seller analytics."""

import asyncio

from app.core.cache import cache
from app.domains.insights.engine import product_insights
from app.domains.products.schemas import ProductsResponse, SellerMetric
from app.shared import queries
from app.shared.builders import category_metrics
from app.shared.filters import Filters
from app.shared.schemas import Scope
from app.shared.utils import count_card, money_card

TOP_SELLERS = 20


async def get_products_analytics(filters: Filters) -> ProductsResponse:
    async def load() -> ProductsResponse:
        totals, rows, sellers = await asyncio.gather(
            queries.totals(filters), queries.by_category(filters), queries.by_seller(filters, TOP_SELLERS),
        )
        categories = category_metrics(rows)
        return ProductsResponse(
            scope=Scope.of(filters),
            kpis={
                "total_categories": count_card("Product Categories", len(categories)),
                "total_items_sold": count_card("Total Items Sold", int(totals["items"])),
                "total_revenue": money_card("Total Revenue", float(totals["revenue"])),
            },
            categories=categories,
            top_sellers=[
                SellerMetric(
                    seller_id=s["seller_id"], seller_city=s["city"], seller_state=s["state"],
                    orders_fulfilled=int(s["orders"]), items_sold=int(s["items"]),
                    total_revenue_generated=float(s["revenue"]),
                )
                for s in sellers
            ],
            insights=product_insights(categories),
        )

    return await cache.get_or_load(filters.cache_key("products"), ProductsResponse, load)
