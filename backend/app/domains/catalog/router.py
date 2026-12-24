"""Filter options and global search."""

import asyncio
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.core.cache import cache
from app.core.database import fetch_all
from app.shared.filters import Filters
from app.shared.queries import Month, by_seller, calendar
from app.shared.schemas import APIResponse

router = APIRouter(tags=["Catalog"])

STATE_NAMES = {
    "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará",
    "DF": "Distrito Federal", "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso",
    "MS": "Mato Grosso do Sul", "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná",
    "PE": "Pernambuco", "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte",
    "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}
SEGMENTS = {
    "new": ("One-time buyers", "Exactly one order and under R$ 1,000 in total"),
    "repeat": ("Repeat buyers", "Two or more orders and under R$ 1,000 in total"),
    "vip": ("VIP", "At least R$ 1,000 in total, whatever the number of orders"),
}


class Option(BaseModel):
    value: str
    label: str
    hint: str | None = None


class FilterOptions(BaseModel):
    months: list[Month]
    states: list[Option]
    categories: list[Option]
    segments: list[Option]
    sellers: list[Option]


class SearchResult(BaseModel):
    kind: Literal["month", "state", "category", "seller"]
    value: str
    label: str


class SearchResponse(BaseModel):
    results: list[SearchResult]


async def filter_options() -> FilterOptions:
    async def load() -> FilterOptions:
        months, states, categories, sellers = await asyncio.gather(
            calendar(),
            fetch_all("SELECT state_code AS value FROM reporting_state_summary ORDER BY state_code"),
            fetch_all("SELECT product_category AS value FROM reporting_category_summary ORDER BY product_category"),
            by_seller(Filters(), 100),
        )
        return FilterOptions(
            months=months.months,
            states=[Option(value=s["value"], label=STATE_NAMES.get(s["value"], "Unknown state")) for s in states],
            categories=[Option(value=c["value"], label=c["value"].replace("_", " ").title()) for c in categories],
            segments=[Option(value=v, label=name, hint=hint) for v, (name, hint) in SEGMENTS.items()],
            sellers=[
                Option(value=s["seller_id"], label=f"{s['city'].title()} ({s['state']})", hint=s["seller_id"][:8])
                for s in sellers
            ],
        )

    return await cache.get_or_load("filter-options", FilterOptions, load)


@router.get("/filters")
async def filters() -> APIResponse[FilterOptions]:
    """Every value the filters accept."""
    return APIResponse(data=await filter_options())


@router.get("/search")
async def search(q: Annotated[str, Query(min_length=2, max_length=64)]) -> APIResponse[SearchResponse]:
    """Match months, states, categories and top sellers by name or code."""
    needle = q.strip().casefold()
    options = await filter_options()
    results = [SearchResult(kind="month", value=m.month, label=m.month) for m in options.months if needle in m.month]
    for kind, group in (("state", options.states), ("category", options.categories), ("seller", options.sellers)):
        results += [
            SearchResult(kind=kind, value=o.value, label=o.label) for o in group
            if needle in o.label.casefold() or needle in o.value.casefold()
        ]
    return APIResponse(data=SearchResponse(results=results[:12]))
