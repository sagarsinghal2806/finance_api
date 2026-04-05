# 💳 Finance Data Processing & Access Control API

A production-ready, secure backend designed for high-integrity financial record management. This project was developed as an internship submission to demonstrate architectural maturity, focusing on **granular security (RBAC)**, **immutable audit trails**, and **statistical anomaly detection**.

## 🚀 The Mission
In fintech, "good enough" isn't enough. I built this API to solve three specific problems:
1.  **Role Explosion:** Preventing "role-bloat" using atomic permission-based access.
2.  **The "Delete" Problem:** Implementing soft-deletes and immutable logs for compliance.
3.  **Silent Errors:** Using Z-Score analysis to catch unusual data entries before they become accounting nightmares.

---

## 🛠️ Tech Stack

| Layer | Technology |
| :--- | :--- |
| **Framework** | **FastAPI** (Python 3.10+, fully asynchronous) |
| **Database** | **MongoDB Atlas** (Cloud-hosted) via **Motor** |
| **Auth** | **JWT** (HS256) + **Bcrypt** password hashing |
| **Validation** | **Pydantic v2** (Strict data enforcement) |
| **Analytics** | **NumPy** (Vectorized Z-Score calculations) |
| **Documentation** | **Swagger UI / OpenAPI** (Interactive testing) |

---

## 🏗️ Project Architecture

```text
finance_api/
├── main.py              # App entry point & index-driven lifespan
├── seed.py              # Mock data generator (3 roles, 50+ records)
├── config/              # Database & environment wiring
├── middleware/          # Security gates (Auth & RBAC logic)
├── models/              # Pydantic schemas (The "source of truth")
├── routers/             # Clean, decoupled API endpoints
└── services/            # The "Brain" (Business logic, ML, & Auditing)

---

### 🔐 Deep Dive: Permission-Based RBAC
Most beginners check roles directly (e.g., if user.role == "admin"). That approach breaks the moment you need a "Junior Admin" or a "Super Viewer.
"I implemented Atomic Permission Strings. Instead of checking who the user is, the API checks what the user is allowed to do.
Python
# The logic: Route handlers stay clean and descriptive
@router.post("/records")
async def create_record(user = Depends(require_permission("CAN_EDIT_RECORDS"))):
    ...
Why this matters:
Zero Logic Duplication: All security logic lives in one middleware factory.
Scalability: Adding a "Manager" role takes 5 seconds—you just give them a list of permission strings.
Transparency: Every endpoint explicitly states its requirements in the code.

---

### 📈 Intelligent Anomaly Detection
Instead of hardcoded limits (like "flag anything over ₹50k"), I used the NumPy-powered PredictiveService to calculate spending baselines.
The Math: $Z$-Score (Gaussian Outlier Detection)
When a transaction is submitted, the API looks at the user’s history for that specific category and calculates:
$$Z = \frac{|x - \mu|}{\sigma}$$
Where:
$x$ = New transaction amount.
$\mu$ = Historical mean for this user/category.
$\sigma$ = Standard deviation.
The "3-Sigma" Rule: If $Z > 3$, the transaction is statistically an outlier (99.7% different from the norm) and is flagged as a potential_anomaly. This allows the system to learn that ₹1,00,000 for "Payroll" is normal, but ₹5,000 for "Office Supplies" is suspicious.

---

### 🏛️ Data Integrity Patterns
1. Immutable Audit Trail
Mutating financial data is a high-risk action. Every PUT or DELETE request automatically triggers the AuditService, which snapshots the "Before" and "After" states into a separate MongoDB collection. This creates a permanent, tamper-proof history for compliance (SOX/PCI-DSS).
2. Soft-Deletes
We never truly "delete" money. Records are marked with is_deleted: true. This preserves data for historical reports while removing them from the active UI view.
3. Aggregation Pipelines
Dashboard stats aren't calculated in Python. I used MongoDB Aggregation Pipelines to sum and group millions of records directly on the database server, keeping the API fast and memory-efficient.

---

### 🛠️ Setup & Execution
1. Environment Configuration
Create a .env file in the root directory:
Plaintext
MONGO_URI=mongodb+srv://<user>:<pass>@clusteraura.mongodb.net/finance_db
JWT_SECRET=your_random_secret_here
2. Quick StartBash
# Install dependencies
pip install -r requirements.txt
# Seed the database with Admin, Analyst, and Viewer accounts
python seed.py
# Launch the server
uvicorn main:app --reload
3. Testing the API
Open your browser to http://localhost:8000/docs.
Step 1: Use admin@example.com / admin123 to get a JWT token.
Step 2: Click Authorize and paste the token.
Step 3: Explore the endpoints—try deleting a record as a "Viewer" to see the RBAC in action!

---

## Developed by Sagar Singhal — April 2026
