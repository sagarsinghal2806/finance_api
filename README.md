


<div align="center">

# 💳 Finance Data Processing & Access Control API

**A production-ready, secure backend for high-integrity financial record management.**

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![MongoDB](https://img.shields.io/badge/MongoDB-Atlas-47A248?style=for-the-badge&logo=mongodb&logoColor=white)
![JWT](https://img.shields.io/badge/Auth-JWT%20%2B%20Bcrypt-000000?style=for-the-badge&logo=jsonwebtokens&logoColor=white)
![Pydantic](https://img.shields.io/badge/Validation-Pydantic%20v2-E92063?style=for-the-badge)

*Developed by **Sagar Singhal** — April 2026*

</div>

---

## 🎯 The Mission

In fintech, *"good enough"* isn't enough. This API was built to solve three specific, real-world problems:

| Problem | Solution Implemented |
|---|---|
| **Role Explosion** | Atomic permission strings instead of bloated role hierarchies |
| **The Delete Problem** | Soft-deletes + immutable audit snapshots for full compliance |
| **Silent Errors** | Z-Score anomaly detection to catch unusual entries before they compound |

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Framework | FastAPI (Python 3.12+, fully asynchronous) |
| Database | MongoDB Atlas (Cloud-hosted) via Motor (async driver) |
| Auth | JWT (HS256) + Bcrypt password hashing |
| Validation | Pydantic v2 — strict data enforcement |
| Analytics | NumPy — vectorised Z-Score calculations |
| Documentation | Swagger UI / OpenAPI — interactive testing at `/docs` |

---

## 🏗️ Project Architecture

```
finance_api/
├── main.py                    # App entry point, CORS, index-driven lifespan
├── seed.py                    # Mock data generator (3 roles, 50+ records)
├── requirements.txt
├── .env.example
│
├── config/
│   └── database.py            # Motor async client & environment wiring
│
├── middleware/
│   ├── auth.py                # JWT decode, bcrypt, OAuth2PasswordBearer
│   └── rbac.py                # Permission-based dependency factory
│
├── models/
│   └── schemas.py             # Pydantic v2 schemas — the source of truth
│
├── routers/
│   ├── auth.py                # POST /register  POST /login
│   ├── finance.py             # Full CRUD on /records
│   └── dashboard.py           # GET /dashboard  GET /dashboard/export
│
└── services/
    ├── finance_service.py     # CRUD orchestration + soft-delete logic
    ├── dashboard_service.py   # MongoDB aggregation pipeline
    ├── audit_service.py       # Immutable before/after snapshots
    └── predictive_service.py  # Z-Score anomaly detection (NumPy)
```

---

## 🔐 Deep Dive: Permission-Based RBAC

Most implementations check roles directly:

```python
# ❌ The naive approach — breaks the moment requirements get nuanced
if user["role"] != "admin":
    raise HTTPException(403, "Forbidden")
```

This breaks the moment you need a "Junior Admin" or a "Senior Viewer." Roles are coarse labels — they bundle many capabilities together, and every edge case spawns a new role.

This API uses **atomic permission strings** instead. The route doesn't ask *who you are* — it asks *what you're allowed to do.*

```python
# ✅ Permission-based — every endpoint declares its own requirement
@router.post("/records")
async def create_record(
    user = Depends(require_permission("CAN_EDIT_RECORDS"))
):
    ...
```

### Why this matters

- **Zero logic duplication** — all security logic lives in one `require_permission()` factory
- **Scalable** — adding a "Manager" role means giving them a list of strings, no schema migration needed
- **Transparent** — every endpoint explicitly states its access requirement in the code itself
- **Wildcard escape hatch** — `ADMIN` permission satisfies any specific check without hardcoding special cases everywhere

### Permission Matrix

| Permission | Admin | Analyst | Viewer |
|---|:---:|:---:|:---:|
| `ADMIN` | ✅ | — | — |
| `CAN_EDIT_RECORDS` | ✅ | — | — |
| `CAN_READ_ANALYTICS` | ✅ | ✅ | — |
| `CAN_EXPORT_REPORTS` | ✅ | ✅ | — |
| `CAN_VIEW_RECORDS` | ✅ | — | ✅ |

---

## 📈 Intelligent Anomaly Detection

Instead of hardcoded thresholds like *"flag anything over ₹50,000"* — which would fire on every Payroll transaction — the `PredictiveService` learns each user's spending baseline **per category**.

### The Math: Z-Score (Gaussian Outlier Detection)

When a new EXPENSE transaction is submitted, the service fetches the user's historical amounts for that category and computes:

$$Z = \frac{|x - \mu|}{\sigma}$$

| Symbol | Meaning |
|---|---|
| `x` | The new transaction amount |
| `μ` | Historical mean for this user + category |
| `σ` | Historical standard deviation |

**The 3-Sigma Rule:** If `Z > 3`, the transaction is a statistical outlier — it falls outside 99.7% of the user's historical distribution — and is returned with `"potential_anomaly": true`.

```python
# NOTE: Using Z-Score for anomaly detection here to demonstrate how ML
# can be integrated into traditional fintech CRUD apps.
z_score = abs((amount - mean) / std_dev)
return z_score > 3.0
```

### Why Z-Score over a fixed threshold?

The system learns that ₹1,00,000 for *"Payroll"* is completely normal for one user, while ₹5,000 for *"Coffee"* is suspicious for another. The baseline is personal and category-specific — not a global number someone guessed at.

### Cold-start guards

- Requires **minimum 5 historical records** before flagging — no false positives on new accounts
- If `σ = 0` (all past amounts identical), returns `False` conservatively
- Detection runs **before** inserting the record — the new amount never influences its own evaluation

---

## 🏛️ Data Integrity Patterns

### 1. Immutable Audit Trail

Every `CREATE`, `UPDATE`, and soft-`DELETE` automatically triggers the `AuditService`, which writes a full snapshot of the **before** and **after** states into a separate `audit_logs` collection.

```json
{
  "user_id": "...",
  "action": "UPDATE",
  "record_id": "...",
  "old_values": { "amount": 5000, "category": "Software" },
  "new_values": { "amount": 7500, "category": "Software" },
  "timestamp": "2026-04-01T10:30:00Z"
}
```

This creates a permanent, tamper-proof change history — satisfying financial compliance requirements (SOX, PCI-DSS) where data mutation must be fully auditable.

### 2. Soft Deletes

Records are **never physically removed**. A `DELETE` request sets `is_deleted: true`. The document remains in MongoDB, captured in the audit log, available for compliance queries — but excluded from all active views and aggregations.

### 3. MongoDB Aggregation Pipelines

Dashboard totals are **not calculated in Python**. A single pipeline runs entirely inside MongoDB:

```
$match (user + is_deleted: false)
  → $group (by category + type, $sum amount)
    → $sort (alphabetical)
```

No records cross the network. No in-memory arithmetic. Scales to millions of records without memory pressure.

---

## 🚀 Setup & Execution

### 1. Clone & Install

```bash
git clone https://github.com/sagarsinghal2806/finance-api
cd finance-api
pip install -r requirements.txt
```

### 2. Environment Configuration

```bash
cp .env.example .env
```

Edit `.env`:

```env
MONGO_URI=mongodb+srv://<user>:<pass>@cluster.mongodb.net/finance_db
JWT_SECRET=your_long_random_secret_here
DB_NAME=finance_db
```

### 3. Seed the Database

```bash
python seed.py
```

This creates three users and 50 realistic financial records:

| Role | Email | Password | Access Level |
|---|---|---|---|
| Admin | admin@finance.com | password123 | Full access |
| Analyst | analyst@finance.com | password123 | Read + Export |
| Viewer | viewer@finance.com | password123 | View only |

### 4. Launch

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 5. Explore the API

Open **http://localhost:8000/docs** in your browser.

1. Call `POST /api/auth/login` with `admin@finance.com` / `password123`
2. Copy the returned token → click **Authorize** → paste it
3. Try `GET /api/dashboard` to see aggregated totals
4. Try `DELETE` on any record while logged in as `viewer@finance.com` — watch the RBAC reject it with a clean 403

---

## 📡 API Reference

### Authentication (public)

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/auth/register` | Register a new user |
| `POST` | `/api/auth/login` | Get JWT access token |

### Financial Records (requires auth)

| Method | Endpoint | Required Permission |
|---|---|---|
| `POST` | `/api/records` | `CAN_EDIT_RECORDS` |
| `GET` | `/api/records` | `CAN_READ_ANALYTICS` |
| `PUT` | `/api/records/{id}` | `CAN_EDIT_RECORDS` |
| `DELETE` | `/api/records/{id}` | `CAN_EDIT_RECORDS` |

### Dashboard (requires auth)

| Method | Endpoint | Required Permission |
|---|---|---|
| `GET` | `/api/dashboard` | `CAN_READ_ANALYTICS` |
| `GET` | `/api/dashboard/export` | `CAN_READ_ANALYTICS` |

---

## 📄 License

MIT — free to use, modify, and distribute.

---

<div align="center">
Built with focus on security, scalability, and financial data integrity.<br>
<strong>Sagar Singhal</strong> — April 2026
</div>
```

