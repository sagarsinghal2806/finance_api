"""
Dashboard router — aggregated analytics and report export.

Both endpoints require the CAN_READ_ANALYTICS permission. The summary
is computed via a single MongoDB aggregation pipeline in DashboardService,
avoiding any in-memory processing of raw records.
"""

from typing import Any

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from config.database import get_db
from middleware.rbac import require_permission
from models.schemas import DashboardSummary
from services.dashboard_service import DashboardService

import io
from motor.motor_asyncio import AsyncIOMotorDatabase

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


def _get_service(db: AsyncIOMotorDatabase = Depends(get_db)) -> DashboardService:
    return DashboardService(db)


@router.get("", response_model=DashboardSummary)
async def get_dashboard_summary(
    user: dict[str, Any] = Depends(require_permission("CAN_READ_ANALYTICS")),
    service: DashboardService = Depends(_get_service),
):
    """
    Return aggregated totals: income, expense, net balance, and category breakdown.

    Computed entirely within MongoDB using a groupBy aggregation pipeline.
    No individual records are loaded into application memory.
    """
    return await service.get_summary(user["id"])


@router.get("/export")
async def export_report_csv(
    user: dict[str, Any] = Depends(require_permission("CAN_READ_ANALYTICS")),
    service: DashboardService = Depends(_get_service),
):
    """
    Export the dashboard summary as a downloadable CSV file.

    Returns a `Content-Disposition: attachment` response so browsers
    and API clients treat it as a file download.
    """
    csv_content = await service.export_csv(user["id"])
    return StreamingResponse(
        io.StringIO(csv_content),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=financial_report.csv"},
    )
