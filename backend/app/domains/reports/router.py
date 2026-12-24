from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.domains.reports.schemas import ReportPage, ReportsListResponse
from app.domains.reports.service import REPORTS, Report, get_report_page, stream_report_csv
from app.shared.schemas import APIResponse

router = APIRouter(prefix="/reports", tags=["Reports"])


def _find(report_id: str) -> Report:
    if report_id not in REPORTS:
        raise HTTPException(404, "Report not found")
    return REPORTS[report_id]


ReportDep = Annotated[Report, Depends(_find)]


@router.get("")
async def list_reports() -> APIResponse[ReportsListResponse]:
    """The report catalogue with column types."""
    return APIResponse(data=ReportsListResponse(reports=[r.definition for r in REPORTS.values()]))


@router.get("/{report_id}/data")
async def report_data(
    report: ReportDep,
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> APIResponse[ReportPage]:
    """One page of a report."""
    return APIResponse(data=await get_report_page(report, page, page_size))


@router.get("/{report_id}/export")
async def export_report(report: ReportDep) -> StreamingResponse:
    """The complete report as CSV."""
    return StreamingResponse(
        stream_report_csv(report), media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{report.definition.id}.csv"'},
    )
