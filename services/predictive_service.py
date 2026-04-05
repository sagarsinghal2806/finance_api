"""
PredictiveService — ML-based transaction anomaly detection.

Approach: Z-Score (Gaussian outlier detection)
----------------------------------------------
For a given user and spending category, we fetch all historical expense
amounts and compute the population mean (μ) and standard deviation (σ)
using NumPy for vectorised efficiency.

A Z-Score measures how many standard deviations a new value is from the
historical mean:

    Z = |x - μ| / σ

If Z > 3, the new transaction falls outside 99.7% of the normal distribution
(3-sigma rule). This is a well-established heuristic used in credit card
fraud detection and financial monitoring systems.

Why Z-Score over a simple threshold?
--------------------------------------
A hardcoded threshold (e.g., "flag anything > ₹50,000") doesn't adapt to
user behaviour. A user who regularly spends ₹40,000 on Hardware would have
all their transactions flagged. Z-Score is *relative* — it learns the
user's spending baseline per category before raising an alert.

NOTE: Using Z-Score for anomaly detection here to demonstrate how ML can
be integrated into traditional fintech CRUD apps.

Production extensions:
  - Replace with Isolation Forest or One-Class SVM for multivariate anomalies
    (category + time-of-day + amount + geolocation).
  - Stream historical amounts through a Kafka topic to avoid a blocking
    DB fetch on every transaction write.
"""

import numpy as np
from motor.motor_asyncio import AsyncIOMotorDatabase


class PredictiveService:
    """Stateless anomaly detector — requires at least 5 historical records."""

    # Minimum historical records required for a meaningful Z-Score
    _MIN_SAMPLE_SIZE: int = 5

    # Flag if the new amount is > Z_THRESHOLD standard deviations from the mean
    _Z_THRESHOLD: float = 3.0

    def __init__(self, db: AsyncIOMotorDatabase) -> None:
        self.collection = db["financial_records"]

    async def detect_anomaly(
        self, user_id: str, category: str, amount: float
    ) -> bool:
        """
        Return True if *amount* is a statistical outlier for this user/category.

        Steps:
          1. Fetch historical EXPENSE amounts for (user_id, category).
          2. Guard against insufficient data (< 5 samples).
          3. Compute μ and σ using NumPy (vectorised, avoids Python loop).
          4. Guard against degenerate σ = 0 (all past amounts identical).
          5. Compute Z-Score and compare against the 3-sigma threshold.

        Args:
            user_id:  The authenticated user's ID.
            category: The spending category of the new transaction.
            amount:   The new transaction amount to evaluate.

        Returns:
            True if the amount is anomalous; False otherwise.
        """
        cursor = self.collection.find(
            {
                "user_id": user_id,
                "category": category,
                "type": "EXPENSE",
                "is_deleted": False,
            },
            {"amount": 1, "_id": 0},
        )
        historical_docs = await cursor.to_list(length=None)

        if len(historical_docs) < self._MIN_SAMPLE_SIZE:
            # Not enough data for statistical significance — assume normal
            return False

        amounts = np.array([doc["amount"] for doc in historical_docs], dtype=np.float64)

        mean: float = float(np.mean(amounts))
        std_dev: float = float(np.std(amounts))

        if std_dev == 0.0:
            # All historical amounts are identical — any deviation is anomalous,
            # but we conservatively return False to avoid false positives on
            # users with very consistent spending habits.
            return False

        z_score: float = abs((amount - mean) / std_dev)

        return z_score > self._Z_THRESHOLD
