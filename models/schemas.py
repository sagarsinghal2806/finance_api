"""
Pydantic v2 schema definitions for the Finance Data Processing API.

All models use strict validation and are designed for both request
deserialization and response serialization. MongoDB ObjectId fields
are handled via a custom string alias.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class TransactionType(str, Enum):
    INCOME = "INCOME"
    EXPENSE = "EXPENSE"


class AuditAction(str, Enum):
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"


# ---------------------------------------------------------------------------
# Permission constants (used throughout RBAC layer)
# ---------------------------------------------------------------------------

class Permission(str, Enum):
    ADMIN = "ADMIN"
    CAN_EDIT_RECORDS = "CAN_EDIT_RECORDS"
    CAN_READ_ANALYTICS = "CAN_READ_ANALYTICS"
    CAN_VIEW_RECORDS = "CAN_VIEW_RECORDS"
    CAN_EXPORT_REPORTS = "CAN_EXPORT_REPORTS"


# ---------------------------------------------------------------------------
# User Schemas
# ---------------------------------------------------------------------------

class UserCreate(BaseModel):
    """Schema for user registration requests."""

    email: EmailStr
    password: str = Field(min_length=6)
    name: str = Field(min_length=2)
    permissions: list[str] = Field(
        default=[Permission.CAN_VIEW_RECORDS],
        description="List of permission strings granted to this user.",
    )


class UserLogin(BaseModel):
    """Schema for user login requests."""

    email: EmailStr
    password: str


class UserPublic(BaseModel):
    """Safe public representation of a User (no password hash)."""

    id: str
    email: str
    name: str
    permissions: list[str]
    created_at: datetime


class TokenResponse(BaseModel):
    """JWT token response payload."""

    access_token: str
    token_type: str = "bearer"


# ---------------------------------------------------------------------------
# Financial Record Schemas
# ---------------------------------------------------------------------------

class RecordCreate(BaseModel):
    """Schema for creating a new financial record."""

    amount: float = Field(gt=0, description="Transaction amount — must be positive.")
    category: str = Field(min_length=1, description="Spending/income category.")
    description: Optional[str] = None
    type: TransactionType


class RecordUpdate(BaseModel):
    """Partial update schema — all fields optional."""

    amount: Optional[float] = Field(default=None, gt=0)
    category: Optional[str] = Field(default=None, min_length=1)
    description: Optional[str] = None
    type: Optional[TransactionType] = None


class RecordPublic(BaseModel):
    """Full financial record response, including soft-delete flag."""

    id: str
    user_id: str
    amount: float
    category: str
    description: Optional[str]
    type: TransactionType
    is_deleted: bool
    created_at: datetime
    updated_at: datetime


class RecordCreateResponse(BaseModel):
    """
    Response for record creation — includes the record and an anomaly flag.

    The `potential_anomaly` field is populated by the PredictiveService
    using Z-Score based statistical analysis.
    """

    record: RecordPublic
    potential_anomaly: bool = Field(
        description="True if the transaction amount is > 3 std deviations from the user's category mean."
    )


# ---------------------------------------------------------------------------
# Audit Log Schemas
# ---------------------------------------------------------------------------

class AuditLogPublic(BaseModel):
    """Public representation of an audit trail entry."""

    id: str
    record_id: Optional[str]
    user_id: str
    action: AuditAction
    old_values: Optional[dict[str, Any]]
    new_values: Optional[dict[str, Any]]
    timestamp: datetime


# ---------------------------------------------------------------------------
# Dashboard / Analytics Schemas
# ---------------------------------------------------------------------------

class CategoryBreakdown(BaseModel):
    """Aggregated total per category and transaction type."""

    category: str
    type: TransactionType
    total: float


class DashboardSummary(BaseModel):
    """
    High-level financial summary computed via a single MongoDB aggregation
    pipeline. No in-memory arithmetic — all grouping done at the DB layer.
    """

    total_income: float
    total_expense: float
    net_balance: float
    category_breakdown: list[CategoryBreakdown]
