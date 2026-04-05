"""
Database configuration module.

Uses Motor (async MongoDB driver) with a single shared client instance.
Collections are accessed via the `get_db()` dependency injected into
FastAPI route handlers. This pattern ensures the connection is reused
across requests and is cleanly closed on application shutdown.
"""

import os

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

MONGO_URI = "mongodb+srv://sagar2806:Sagar2806@clusteraura.qijnsdw.mongodb.net/finance_db?retryWrites=true&w=majority&appName=ClusterAura"
DB_NAME = "finance_db"

# Shared client — created once at startup, closed at shutdown
_client: AsyncIOMotorClient | None = None


def get_client() -> AsyncIOMotorClient:
    """Return (or lazily create) the shared Motor client."""
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(MONGO_URI)
    return _client


def get_db() -> AsyncIOMotorDatabase:
    """Return the application database handle."""
    return get_client()[DB_NAME]


async def close_client() -> None:
    """Cleanly close the Motor client — called in app lifespan shutdown."""
    global _client
    if _client is not None:
        _client.close()
        _client = None
