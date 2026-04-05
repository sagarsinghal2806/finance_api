"""
FinanceService — Core business logic for financial record management.

Orchestrates:
  - Record persistence via Motor (async MongoDB)
  - Soft-delete pattern (is_deleted flag, never physical removal)
  - AuditService integration (every mutation is logged)
  - PredictiveService integration (anomaly flag on new EXPENSE records)

All MongoDB documents use Python `str` UUIDs as the `_id` field rather than
ObjectId. This avoids serialisation boilerplate since UUIDs are natively
JSON-serialisable, and aligns with how most REST APIs expose identifiers.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from models.schemas import AuditAction, RecordCreate, RecordPublic, RecordUpdate, TransactionType
from services.audit_service import AuditService
from services.predictive_service import PredictiveService


def _doc_to_public(doc: dict[str, Any]) -> RecordPublic:
    """Convert a raw MongoDB document dict into a RecordPublic Pydantic model."""
    return RecordPublic(
        id=doc["_id"],
        user_id=doc["user_id"],
        amount=doc["amount"],
        category=doc["category"],
        description=doc.get("description"),
        type=TransactionType(doc["type"]),
        is_deleted=doc.get("is_deleted", False),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


class FinanceService:
    """Handles all financial record CRUD operations with audit and anomaly hooks."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db["financial_records"]
        self.audit = AuditService(db)
        self.predictor = PredictiveService(db)

    async def create_record(
        self, user_id: str, data: RecordCreate
    ) -> tuple[RecordPublic, bool]:
        """
        Persist a new financial record and return it with an anomaly flag.

        For EXPENSE records, the PredictiveService is called *before* insertion
        so the anomaly check uses only historical data (the new record must not
        influence its own detection).

        Args:
            user_id: The authenticated user's ID.
            data:    Validated RecordCreate payload.

        Returns:
            A tuple of (RecordPublic, potential_anomaly: bool).
        """
        # Run anomaly detection before inserting (EXPENSE only)
        potential_anomaly = False
        if data.type == TransactionType.EXPENSE:
            potential_anomaly = await self.predictor.detect_anomaly(
                user_id, data.category, data.amount
            )

        now = datetime.now(timezone.utc)
        record_id = str(uuid.uuid4())

        document = {
            "_id": record_id,
            "user_id": user_id,
            "amount": data.amount,
            "category": data.category,
            "description": data.description,
            "type": data.type.value,
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
        }

        await self.collection.insert_one(document)
        await self.audit.log_action(
            user_id=user_id,
            action=AuditAction.CREATE,
            record_id=record_id,
            old_values=None,
            new_values=document,
        )

        return _doc_to_public(document), potential_anomaly

    async def update_record(
        self, user_id: str, record_id: str, data: RecordUpdate
    ) -> RecordPublic:
        """
        Partially update a financial record, preserving a full audit snapshot.

        Args:
            user_id:   The requesting user's ID (used for audit attribution).
            record_id: The target record's UUID.
            data:      Partial update payload — only non-None fields are applied.

        Returns:
            The updated RecordPublic.

        Raises:
            HTTP 404 if the record doesn't exist or has been soft-deleted.
        """
        old_doc = await self.collection.find_one({"_id": record_id, "is_deleted": False})
        if not old_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found.")

        update_fields: dict[str, Any] = {
            k: (v.value if hasattr(v, "value") else v)
            for k, v in data.model_dump(exclude_none=True).items()
        }
        update_fields["updated_at"] = datetime.now(timezone.utc)

        await self.collection.update_one(
            {"_id": record_id}, {"$set": update_fields}
        )

        new_doc = await self.collection.find_one({"_id": record_id})

        await self.audit.log_action(
            user_id=user_id,
            action=AuditAction.UPDATE,
            record_id=record_id,
            old_values=old_doc,
            new_values=new_doc,
        )

        return _doc_to_public(new_doc)  # type: ignore[arg-type]

    async def soft_delete_record(self, user_id: str, record_id: str) -> None:
        """
        Soft-delete a record by setting `is_deleted = True`.

        The document is never physically removed. The previous state is
        captured in the audit log before the flag is flipped.

        Args:
            user_id:   The requesting user's ID.
            record_id: The target record's UUID.

        Raises:
            HTTP 404 if the record doesn't exist or is already deleted.
        """
        old_doc = await self.collection.find_one({"_id": record_id, "is_deleted": False})
        if not old_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found.")

        now = datetime.now(timezone.utc)
        await self.collection.update_one(
            {"_id": record_id},
            {"$set": {"is_deleted": True, "updated_at": now}},
        )

        await self.audit.log_action(
            user_id=user_id,
            action=AuditAction.DELETE,
            record_id=record_id,
            old_values=old_doc,
            new_values={"is_deleted": True},
        )

    async def get_records(
        self,
        user_id: str,
        category: Optional[str] = None,
        tx_type: Optional[str] = None,
    ) -> list[RecordPublic]:
        """
        Retrieve all non-deleted records for a user, with optional filters.

        Args:
            user_id:  The authenticated user's ID.
            category: Optional category filter.
            tx_type:  Optional type filter ("INCOME" | "EXPENSE").

        Returns:
            A list of RecordPublic models ordered newest-first.
        """
        query: dict[str, Any] = {"user_id": user_id, "is_deleted": False}
        if category:
            query["category"] = category
        if tx_type:
            query["type"] = tx_type.upper()

        cursor = self.collection.find(query).sort("created_at", -1)
        docs = await cursor.to_list(length=None)
        return [_doc_to_public(doc) for doc in docs]
