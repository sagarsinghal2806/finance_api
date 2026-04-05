# Finance Data Processing & Access Control API

A high-performance, secure backend for financial record management — built as an internship submission to demonstrate senior-level architectural thinking, financial data integrity patterns, and ML integration in a real-world fintech context.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Framework | FastAPI (Python 3.12+, async) |
| Database | MongoDB with Motor (async driver) |
| Auth | JWT (HS256) + bcrypt via passlib |
| Validation | Pydantic v2 — strict request/response schemas |
| Anomaly Detection | NumPy Z-Score (PredictiveService) |
| RBAC | Permission-based FastAPI dependency injection |

---

## Project Structure

```
finance_api/
├── main.py                          # FastAPI app, lifespan, middleware, router registration
├── seed.py                          # Database seeder — 3 users + 50 records
├── requirements.txt
├── .env.example
│
├── models/
│   └── schemas.py                   # All Pydantic v2 models (User, Record, Audit, Dashboard)
│
├── config/
│   └── database.py                  # Motor async client + index creation
│
├── middleware/
│   ├── auth.py                      # JWT decode, bcrypt, OAuth2PasswordBearer
│   └── rbac.py                      # Permission-based dependency factory
│
├── services/
│   ├── finance_service.py           # CRUD with soft-delete, audit + anomaly hooks
│   ├── dashboard_service.py         # MongoDB aggregation pipeline
│   ├── audit_service.py             # Immutable audit trail writer
│   └── predictive_service.py        # Z-Score anomaly detection (NumPy)
│
└── routers/
    ├── auth.py                      # POST /register, POST /login
    ├── finance.py                   # CRUD on /records
    └── dashboard.py                 # GET /dashboard, GET /dashboard/export
```

---

## Getting Started

### Prerequisites

- Python 3.12+
- MongoDB running locally (`mongod`) or a MongoDB Atlas URI

### Installation

```bash
# Clone the repo
git clone <your-repo-url>
cd finance_api

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env — set MONGO_URI and JWT_SECRET
```

### Seed the Database

```bash
python seed.py
```

This creates three users and 50 realistic financial records:

| Role    | Email                  | Password     | Permissions |
|---------|------------------------|--------------|-------------|
| Admin   | admin@finance.com      | password123  | ADMIN (wildcard) |
| Analyst | analyst@finance.com    | password123  | CAN_READ_ANALYTICS, CAN_EXPORT_REPORTS |
| Viewer  | viewer@finance.com     | password123  | CAN_VIEW_RECORDS |

### Run the Server

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

API docs available at: `http://localhost:8000/docs`

---

## API Reference

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register a new user |
| POST | `/api/auth/login` | Get JWT access token |

### Financial Records

All endpoints require `Authorization: Bearer <token>`.

| Method | Endpoint | Permission Required |
|--------|----------|---------------------|
| POST | `/api/records` | `CAN_EDIT_RECORDS` |
| GET | `/api/records` | `CAN_READ_ANALYTICS` |
| PUT | `/api/records/{id}` | `CAN_EDIT_RECORDS` |
| DELETE | `/api/records/{id}` | `CAN_EDIT_RECORDS` |

### Dashboard

| Method | Endpoint | Permission Required |
|--------|----------|---------------------|
| GET | `/api/dashboard` | `CAN_READ_ANALYTICS` |
| GET | `/api/dashboard/export` | `CAN_READ_ANALYTICS` |

---

## Architectural Decisions

### Why Permission-Based RBAC Over Simple Role Checks

Most introductory RBAC implementations check a user's `role` field directly in each route handler:

```python
# ❌ Naive role-based approach
if user["role"] != "admin":
    raise HTTPException(403, "Forbidden")
```

This approach breaks down in real systems for a predictable reason: roles are coarse labels that bundle many capabilities together. The moment a business requirement creates an edge case — an Analyst who can export reports but cannot edit records, a Senior Viewer who can read analytics but not raw transaction data — the role matrix explodes. You end up with roles like `ANALYST_WITH_EXPORT`, `SENIOR_ANALYST_NO_EDIT`, and so on.

This system uses **atomic permission strings** instead:

```python
# ✅ Permission-based approach
@router.post("/records")
async def create_record(
    user = Depends(require_permission("CAN_EDIT_RECORDS"))
):
    ...
```

Each route declares exactly the capability it requires. User profiles carry a list of permission strings. The RBAC check is a single set-membership test. Benefits:

- **Self-documenting**: Reading a route handler tells you precisely what access it requires.
- **Extensible without schema changes**: Adding a new capability means adding a new string constant, not a new role row.
- **Diff-friendly**: Permission changes in code review are explicit and reviewable.
- **Superuser escape hatch**: `ADMIN` permission satisfies any specific check without embedding special logic in every route.

The `require_permission()` factory returns a FastAPI dependency that (a) authenticates the bearer token and (b) checks permissions — so route handlers receive the user context without any additional DB round-trips.

---

### How the ML Anomaly Detection Works

The `PredictiveService` integrates a lightweight statistical model directly into the transaction creation pipeline.

**Method: Z-Score (Gaussian Outlier Detection)**

For a given `(user_id, category)` pair, we fetch all historical EXPENSE amounts from MongoDB and compute:

```
Z = |x - μ| / σ
```

Where:
- `x` = the new transaction amount
- `μ` = mean of historical amounts for this user/category (via `np.mean`)
- `σ` = standard deviation of historical amounts (via `np.std`)

If `Z > 3`, the transaction falls outside 99.7% of the historical distribution (the 3-sigma rule). It is flagged with `potential_anomaly: true` in the response.

```python
# NOTE: Using Z-Score for anomaly detection here to demonstrate how ML
# can be integrated into traditional fintech CRUD apps.
z_score = abs((amount - mean) / std_dev)
return z_score > 3.0
```

**Why Z-Score?**

- **Adaptive baseline**: Unlike a hardcoded threshold, Z-Score learns the user's spending pattern per category. A user who regularly spends ₹80,000 on Payroll won't be flagged; a user who typically spends ₹500 on Office Supplies will be flagged if they submit ₹50,000.
- **No training required**: It operates on live query results with no model training step, making it production-deployable on day one.
- **Interpretable**: The Z-Score value can be logged in the audit trail, giving compliance teams a quantifiable reason for each flag.

**Guards against false positives:**

1. Requires at least 5 historical records before flagging (cold-start protection).
2. If `σ = 0` (all past amounts identical), returns `False` conservatively.
3. Anomaly detection runs *before* inserting the record, so the new transaction doesn't influence its own detection.

**Production extension path:**

- Replace with **Isolation Forest** for multivariate anomalies (amount + time-of-day + category + IP geolocation).
- Stream historical amounts through a **Kafka topic** to decouple anomaly detection latency from the write path.
- Store Z-Score values in the audit log for downstream compliance reporting.

---

## Data Integrity Patterns

### Soft Deletes

Records are never physically removed from MongoDB. Instead, `is_deleted: true` is set. This means:

- Deleted records remain queryable for compliance audits.
- The audit log captures the full pre-deletion snapshot.
- Aggregation pipelines simply filter `is_deleted: false` — no joins or tombstones needed.

### Immutable Audit Trail

Every CREATE, UPDATE, and DELETE on a `FinancialRecord` writes an `AuditLog` document capturing:

```json
{
  "user_id": "...",
  "action": "UPDATE",
  "record_id": "...",
  "old_values": { "amount": 5000, "category": "Software" },
  "new_values": { "amount": 7500, "category": "Software" },
  "timestamp": "2025-04-01T10:30:00Z"
}
```

This pattern satisfies common financial compliance requirements (SOX, PCI-DSS) where a complete history of data changes must be preserved.

### MongoDB Aggregation Pipeline (Dashboard)

The dashboard summary is computed in a single pipeline call — no records are transferred to the application server:

```
$match (user + is_deleted) → $group (by category + type, $sum amount) → $sort
```

This scales to millions of records without memory pressure, unlike approaches that load all records and sum in Python.

---

## License

MIT
