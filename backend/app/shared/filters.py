"""The dashboard filters, validated once and turned into SQL in one place."""

from typing import Annotated, Literal

from fastapi import Query
from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints

ALL_VALUES = {"", "all", "all_time", "none", "null", "undefined"}


def _blank_to_none(value: object) -> object:
    if isinstance(value, str):
        value = value.strip()
        return None if value.lower() in ALL_VALUES else value
    return value


def _state(value: object) -> object:
    value = _blank_to_none(value)
    if isinstance(value, str):
        return value.lower() if value.lower() == "unknown" else value.upper()
    return value


Optional = BeforeValidator(_blank_to_none)

COLUMNS = {
    "month": "month_year",
    "state": "state_code",
    "category": "product_category_name_english",
    "segment": "segment",
    "seller": "seller_id",
}


class Filters(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    month: Annotated[Annotated[str, StringConstraints(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")] | None, Optional] = None
    state: Annotated[
        Annotated[str, StringConstraints(pattern=r"^([A-Z]{2}|unknown)$")] | None, BeforeValidator(_state)
    ] = None
    category: Annotated[Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,64}$")] | None, Optional] = None
    segment: Annotated[Literal["new", "repeat", "vip"] | None, Optional] = None
    seller: Annotated[Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{32}$")] | None, Optional] = None

    def without(self, *names: str) -> "Filters":
        return self.model_copy(update=dict.fromkeys(names))

    @property
    def active(self) -> dict[str, str]:
        return self.model_dump(exclude_none=True)

    @property
    def needs_item_grain(self) -> bool:
        """Category and seller vary within an order, so they need the item-level table."""
        return self.category is not None or self.seller is not None

    @property
    def repeat_rate_is_meaningful(self) -> bool:
        """False for one segment (defined by the number of orders) or one month (too short to return)."""
        return self.segment is None and self.month is None

    def where(self) -> tuple[str, dict[str, str]]:
        """Return a parameterised WHERE clause (empty when nothing is active) and its params."""
        active = self.active
        clause = " AND ".join(f"{COLUMNS[name]} = :{name}" for name in active)
        return (f"WHERE {clause}" if clause else ""), active

    def cache_key(self, prefix: str) -> str:
        return prefix + ":" + "&".join(f"{k}={v}" for k, v in sorted(self.active.items()))


FilterParams = Annotated[Filters, Query()]
