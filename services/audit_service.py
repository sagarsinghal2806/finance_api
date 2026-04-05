"""
AuditService — Immutable audit trail for financial record mutations.

Every CREATE, UPDATE, and soft-DELETE on a FinancialRecord writes an
AuditLog document capturing:
  - who performed the action (user_id)
  - what action occurred
  - the full previous state (old_values) as a snapshot
  - the full new state (new_values) as a snapshot

This pattern satisfies common financial compliance requirements (SOX, PCI-DSS)
where an immutable history of data changes must be preserved. Soft deletes
are used on records themselves so no data is ever physically destroyed.
"""

from datetime import datetime, timezone
from typing import Any, Optional

from motor.motor_asyncio import AsyncIOMotorDatabase

from models.schemas import AuditAction


class AuditService:
    """Writes structured audit log entries into the `audit_logs` collection."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db["audit_logs"]

    async def log_action(
        self,
        user_id: str,
        action: AuditAction,
        record_id: Optional[str],
        old_values: Optional[dict[str, Any]],
        new_values: Optional[dict[str, Any]],
    ) -> None:
        """
        Persist a single audit event.

        Args:
            user_id:    ID of the user who triggered the change.
            action:     One of CREATE | UPDATE | DELETE.
            record_id:  The affected financial record's ID (None for user-level events).
            old_values: Snapshot of the record *before* the mutation.
            new_values: Snapshot of the record *after* the mutation.
        """
        entry = {
            "user_id": user_id,
            "action": action.value,
            "record_id": record_id,
            "old_values": old_values,
            "new_values": new_values,
            "timestamp": datetime.now(timezone.utc),
        }
        await self.collection.insert_one(entry)
