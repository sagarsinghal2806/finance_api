"""
DashboardService — High-performance financial aggregations.

All summarisation work happens inside a single MongoDB Aggregation Pipeline.
The pipeline executes entirely within the database engine — no records are
transferred to the application server for in-memory arithmetic.

Pipeline stages:
  1. $match  — Filter to this user's non-deleted records only.
  2. $group  — Group by (category, type), summing amounts per group.
  3. $sort   — Order results alphabetically by category for consistency.

A second `$facet`-style accumulation at the Python layer computes totals
from the already-grouped data (each group document is a small dict, not a
full record), keeping network transfer minimal.

Why not two separate queries?
-------------------------------
A naive implementation might run one query for totals and another for the
category breakdown. That's two round trips with potential consistency gaps
(records could be inserted between calls). The single pipeline guarantees
a consistent snapshot at one point in time.
"""

import io
import csv
from motor.motor_asyncio import AsyncIOMotorDatabase

from models.schemas import CategoryBreakdown, DashboardSummary, TransactionType


class DashboardService:
    """Provides aggregated financial summaries and report exports."""

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db["financial_records"]

    async def get_summary(self, user_id: str) -> DashboardSummary:
        """
        Compute total income, total expense, net balance, and per-category
        breakdown in a single MongoDB aggregation pipeline call.

        Args:
            user_id: The authenticated user's ID.

        Returns:
            A DashboardSummary with all financial totals.
        """
        pipeline = [
            # Stage 1 — Scope to this user, excluding soft-deleted records
            {
                "$match": {
                    "user_id": user_id,
                    "is_deleted": False,
                }
            },
            # Stage 2 — Group by (category, type), summing amounts
            {
                "$group": {
                    "_id": {
                        "category": "$category",
                        "type": "$type",
                    },
                    "total": {"$sum": "$amount"},
                }
            },
            # Stage 3 — Sort for deterministic output
            {
                "$sort": {"_id.category": 1, "_id.type": 1}
            },
        ]

        cursor = self.collection.aggregate(pipeline)
        grouped_docs = await cursor.to_list(length=None)

        total_income: float = 0.0
        total_expense: float = 0.0
        category_breakdown: list[CategoryBreakdown] = []

        for doc in grouped_docs:
            category: str = doc["_id"]["category"]
            tx_type: str = doc["_id"]["type"]
            total: float = doc["total"]

            if tx_type == TransactionType.INCOME:
                total_income += total
            elif tx_type == TransactionType.EXPENSE:
                total_expense += total

            category_breakdown.append(
                CategoryBreakdown(
                    category=category,
                    type=TransactionType(tx_type),
                    total=total,
                )
            )

        return DashboardSummary(
            total_income=total_income,
            total_expense=total_expense,
            net_balance=total_income - total_expense,
            category_breakdown=category_breakdown,
        )

    async def export_csv(self, user_id: str) -> str:
        """
        Generate a CSV report string from the dashboard summary.

        Uses Python's `csv` module to ensure correct quoting of category
        names that may contain commas.

        Args:
            user_id: The authenticated user's ID.

        Returns:
            A UTF-8 CSV string ready to be sent as a file attachment.
        """
        summary = await self.get_summary(user_id)

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow(["Category", "Type", "Total (INR)"])
        for item in summary.category_breakdown:
            writer.writerow([item.category, item.type.value, f"{item.total:.2f}"])

        writer.writerow([])
        writer.writerow(["Summary", "", ""])
        writer.writerow(["Total Income", "", f"{summary.total_income:.2f}"])
        writer.writerow(["Total Expense", "", f"{summary.total_expense:.2f}"])
        writer.writerow(["Net Balance", "", f"{summary.net_balance:.2f}"])

        return output.getvalue()
