from typing import Literal

from pydantic import BaseModel

ColumnType = Literal["text", "integer", "money", "boolean", "date"]


class ReportColumn(BaseModel):
    name: str
    label: str
    type: ColumnType


class ReportDefinition(BaseModel):
    id: str
    name: str
    description: str
    category: str
    columns: list[ReportColumn]


class ReportsListResponse(BaseModel):
    reports: list[ReportDefinition]


class Pagination(BaseModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class ReportPage(BaseModel):
    columns: list[ReportColumn]
    rows: list[dict[str, str | int | float | bool | None]]
    pagination: Pagination
