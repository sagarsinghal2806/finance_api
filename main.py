"""
Finance Data Processing & Access Control API
============================================

Entry point for the FastAPI application.

Architecture overview
---------------------
Layer             | Technology
------------------|-----------------------------
Transport         | FastAPI + Uvicorn (ASGI)
Database          | MongoDB via Motor (async)
Auth              | JWT (HS256) + bcrypt
Validation        | Pydantic v2
RBAC              | Permission-based dependency injection
Anomaly Detection | NumPy Z-Score (PredictiveService)
Audit Trail       | Automatic — every mutation is logged

Startup / shutdown lifecycle
-----------------------------
The `lifespan` context manager creates MongoDB indexes at startup
(ensuring unique emails and fast queries on user_id + category),
then gracefully closes the Motor client on shutdown.
"""
import bcrypt
try:
    bcrypt.__about__
except AttributeError:
    # This tricks passlib into working with newer bcrypt versions
    bcrypt.__about__ = type('about', (object,), {'__version__': bcrypt.__version__})

# ... your existing imports follow below ...
from contextlib import asynccontextmanager
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config.database import close_client, get_db
from routers.auth import router as auth_router
from routers.dashboard import router as dashboard_router
from routers.finance import router as finance_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Application lifespan handler.

    On startup: create MongoDB indexes for performance and data integrity.
    On shutdown: close the Motor connection pool cleanly.
    """
    db = get_db()

    # Unique index on user email — enforced at DB level, not just app level
    await db["users"].create_index("email", unique=True)

    # Compound index to accelerate per-user record queries and aggregations
    await db["financial_records"].create_index([("user_id", 1), ("is_deleted", 1)])
    await db["financial_records"].create_index([("user_id", 1), ("category", 1), ("type", 1)])

    # Index for audit log lookups by record
    await db["audit_logs"].create_index([("record_id", 1), ("timestamp", -1)])

    print("✅ MongoDB indexes created — server ready.")
    yield

    await close_client()
    print("🔴 MongoDB connection closed.")


app = FastAPI(
    title="Finance Data Processing & Access Control API",
    description=(
        "A high-performance, secure backend for financial record management. "
        "Features granular RBAC, immutable audit logging, MongoDB aggregation pipelines, "
        "and ML-based transaction anomaly detection via Z-Score analysis."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — tighten origins for production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth_router)
app.include_router(finance_router)
app.include_router(dashboard_router)


@app.get("/api/health", tags=["Health"])
async def health_check():
    """Simple liveness probe — returns 200 if the server is up."""
    return {"status": "ok", "service": "Finance API v1.0.0"}

from fastapi.responses import RedirectResponse

@app.get("/", include_in_schema=False)
async def root():
    """Redirect root to /docs for easier navigation."""
    return RedirectResponse(url="/docs")
