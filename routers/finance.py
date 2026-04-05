"""
Finance router — CRUD operations on FinancialRecord documents.

Every route is guarded by `require_permission()` from the RBAC middleware.
The FinanceService handles all business logic, keeping these handlers thin
and focused purely on HTTP concerns (status codes, response shapes).

Permission matrix:
    POST   /api/records       → CAN_EDIT_RECORDS
    PUT    /api/records/{id}  → CAN_EDIT_RECORDS
    DELETE /api/records/{id}  → CAN_EDIT_RECORDS
    GET    /api/records       → CAN_READ_ANALYTICS
"""

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from config.database import get_db
from middleware.rbac import require_permission
from models.schemas import RecordCreate, RecordCreateResponse, RecordPublic, RecordUpdate
from services.finance_service import FinanceService

router = APIRouter(prefix="/api/records", tags=["Financial Records"])


def _get_service(db: AsyncIOMotorDatabase = Depends(get_db)) -> FinanceService:
    return FinanceService(db)


@router.post("", response_model=RecordCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_record(
    payload: RecordCreate,
    user: dict[str, Any] = Depends(require_permission("CAN_EDIT_RECORDS")),
    service: FinanceService = Depends(_get_service),
):
    """
    Create a new financial record.

    For EXPENSE transactions, the PredictiveService runs Z-Score anomaly
    detection against the user's historical category spend. The result is
    returned in the `potential_anomaly` flag — the record is always saved
    regardless of the flag value (flagging is advisory, not blocking).
    """
    record, potential_anomaly = await service.create_record(user["id"], payload)
    return RecordCreateResponse(record=record, potential_anomaly=potential_anomaly)


@router.get("", response_model=list[RecordPublic])
async def get_records(
    category: Optional[str] = Query(default=None, description="Filter by category"),
    type: Optional[str] = Query(default=None, description="Filter by type: INCOME or EXPENSE"),
    user: dict[str, Any] = Depends(require_permission("CAN_READ_ANALYTICS")),
    service: FinanceService = Depends(_get_service),
):
    """
    Retrieve all non-deleted financial records for the authenticated user.

    Supports optional filtering by `category` and/or `type` query parameters.
    """
    return await service.get_records(user["id"], category=category, tx_type=type)


@router.put("/{record_id}", response_model=RecordPublic)
async def update_record(
    record_id: str,
    payload: RecordUpdate,
    user: dict[str, Any] = Depends(require_permission("CAN_EDIT_RECORDS")),
    service: FinanceService = Depends(_get_service),
):
    """
    Partially update a financial record.

    Only fields supplied in the request body are updated. The full previous
    state is captured in the audit log before any changes are applied.
    """
    return await service.update_record(user["id"], record_id, payload)


@router.delete("/{record_id}", status_code=status.HTTP_200_OK)
async def delete_record(
    record_id: str,
    user: dict[str, Any] = Depends(require_permission("CAN_EDIT_RECORDS")),
    service: FinanceService = Depends(_get_service),
):
    """
    Soft-delete a financial record.

    Sets `is_deleted = True` — the document is never physically removed.
    The record is excluded from all future queries and aggregations.
    """
    await service.soft_delete_record(user["id"], record_id)
    return {"message": "Record deleted successfully."}
