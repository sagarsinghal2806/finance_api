"""
seed.py — Database seeding script.

Populates MongoDB with:
  - 3 users:  Admin, Analyst, Viewer (all with password: password123)
  - 50 realistic financial records assigned to the Admin user
    spread across multiple categories and transaction types.

Usage:
    python seed.py

The script is idempotent — re-running it skips users that already exist
and only inserts the 50 records on first run.

Seeded credentials
------------------
| Role    | Email                  | Password     | Permissions               |
|---------|------------------------|--------------|---------------------------|
| Admin   | admin@finance.com      | password123  | ADMIN                     |
| Analyst | analyst@finance.com    | password123  | CAN_READ_ANALYTICS,       |
|         |                        |              | CAN_EXPORT_REPORTS        |
| Viewer  | viewer@finance.com     | password123  | CAN_VIEW_RECORDS          |
"""

import asyncio
import random
import uuid
from datetime import datetime, timedelta, timezone

from motor.motor_asyncio import AsyncIOMotorClient
from passlib.context import CryptContext

MONGO_URI = "mongodb+srv://sagar2806:Sagar2806@clusteraura.qijnsdw.mongodb.net/?appName=ClusterAura"
DB_NAME = "finance_db"

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ---------------------------------------------------------------------------
# User definitions
# ---------------------------------------------------------------------------

USERS = [
    {
        "email": "admin@finance.com",
        "name": "Admin User",
        "password": "password123",
        "permissions": ["ADMIN"],
    },
    {
        "email": "analyst@finance.com",
        "name": "Analyst User",
        "password": "password123",
        "permissions": ["CAN_READ_ANALYTICS", "CAN_EXPORT_REPORTS"],
    },
    {
        "email": "viewer@finance.com",
        "name": "Viewer User",
        "password": "password123",
        "permissions": ["CAN_VIEW_RECORDS"],
    },
]

# ---------------------------------------------------------------------------
# Realistic financial record templates
# ---------------------------------------------------------------------------

EXPENSE_TEMPLATES = [
    ("Software", "GitHub Teams subscription"),
    ("Software", "AWS EC2 monthly bill"),
    ("Software", "Figma Pro license"),
    ("Software", "Notion workspace"),
    ("Software", "Slack premium plan"),
    ("Hardware", "Dell monitor purchase"),
    ("Hardware", "Logitech keyboard"),
    ("Hardware", "SSD upgrade — development server"),
    ("Hardware", "Webcam for remote meetings"),
    ("Marketing", "Google Ads campaign — Q1"),
    ("Marketing", "LinkedIn sponsored post"),
    ("Marketing", "Content writing freelancer"),
    ("Marketing", "SEO tool subscription"),
    ("Payroll", "Contractor invoice — backend dev"),
    ("Payroll", "UI/UX designer monthly retainer"),
    ("Office Supplies", "A4 paper restock"),
    ("Office Supplies", "Whiteboard markers"),
    ("Office Supplies", "Printer ink cartridges"),
    ("Travel", "Flight — client meeting Bangalore"),
    ("Travel", "Hotel — 3 nights Delhi summit"),
    ("Utilities", "Co-working space monthly rent"),
    ("Utilities", "Internet — 1 Gbps leased line"),
    ("Training", "Udemy course bundle"),
    ("Training", "AWS certification exam fee"),
]

INCOME_TEMPLATES = [
    ("Consulting", "Strategy consulting — FinTech client"),
    ("Consulting", "Code review contract"),
    ("Product Sales", "SaaS subscription revenue — April"),
    ("Product Sales", "One-time licence sale"),
    ("Product Sales", "API access tier upgrade"),
    ("Freelance", "Full-stack project milestone payment"),
    ("Freelance", "Data pipeline development"),
    ("Investment", "Dividend payout — mutual fund"),
    ("Grants", "Startup India seed grant"),
    ("Referral", "Partner referral commission"),
]


def _random_amount(category: str, tx_type: str) -> float:
    """Return a realistic random amount for the given category."""
    ranges = {
        # Expenses
        "Software":       (500,   8_000),
        "Hardware":       (2_000, 25_000),
        "Marketing":      (3_000, 40_000),
        "Payroll":        (15_000, 80_000),
        "Office Supplies":(100,   2_000),
        "Travel":         (4_000, 30_000),
        "Utilities":      (1_000, 12_000),
        "Training":       (500,   8_000),
        # Income
        "Consulting":     (20_000, 150_000),
        "Product Sales":  (5_000,  80_000),
        "Freelance":      (15_000, 100_000),
        "Investment":     (500,    10_000),
        "Grants":         (50_000, 500_000),
        "Referral":       (1_000,  15_000),
    }
    lo, hi = ranges.get(category, (500, 10_000))
    return round(random.uniform(lo, hi), 2)


def _random_date_in_past_year() -> datetime:
    """Return a random datetime within the past 12 months."""
    days_ago = random.randint(0, 365)
    return datetime.now(timezone.utc) - timedelta(days=days_ago)


# ---------------------------------------------------------------------------
# Seed logic
# ---------------------------------------------------------------------------

async def seed() -> None:
    client = AsyncIOMotorClient(MONGO_URI)
    db = client[DB_NAME]

    # Create indexes
    await db["users"].create_index("email", unique=True)
    await db["financial_records"].create_index([("user_id", 1), ("is_deleted", 1)])

    print("🌱 Seeding users...")

    admin_id: str | None = None

    for user_def in USERS:
        existing = await db["users"].find_one({"email": user_def["email"]})
        if existing:
            print(f"   ⏭  {user_def['email']} already exists — skipping.")
            if user_def["email"] == "admin@finance.com":
                admin_id = existing["_id"]
            continue

        user_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        doc = {
            "_id": user_id,
            "email": user_def["email"],
            "name": user_def["name"],
            "password_hash": pwd_context.hash(user_def["password"]),
            "permissions": user_def["permissions"],
            "created_at": now,
            "updated_at": now,
        }
        await db["users"].insert_one(doc)
        print(f"   ✅ Created {user_def['email']} with permissions: {user_def['permissions']}")

        if user_def["email"] == "admin@finance.com":
            admin_id = user_id

    if not admin_id:
        print("❌ Could not resolve admin user ID. Aborting record seeding.")
        client.close()
        return

    print(f"\n🌱 Seeding 50 financial records for admin ({admin_id})...")

    # Build a balanced mix: ~30 expenses, ~20 income entries
    all_templates = (
        [("EXPENSE", cat, desc) for cat, desc in EXPENSE_TEMPLATES] * 2
        + [("INCOME", cat, desc) for cat, desc in INCOME_TEMPLATES] * 2
    )
    random.shuffle(all_templates)
    selected = all_templates[:50]

    records = []
    for tx_type, category, description in selected:
        created_at = _random_date_in_past_year()
        records.append({
            "_id": str(uuid.uuid4()),
            "user_id": admin_id,
            "amount": _random_amount(category, tx_type),
            "category": category,
            "description": description,
            "type": tx_type,
            "is_deleted": False,
            "created_at": created_at,
            "updated_at": created_at,
        })

    await db["financial_records"].insert_many(records)
    print(f"   ✅ Inserted {len(records)} financial records.\n")

    # Summary stats
    income_total = sum(r["amount"] for r in records if r["type"] == "INCOME")
    expense_total = sum(r["amount"] for r in records if r["type"] == "EXPENSE")
    print("📊 Seed summary:")
    print(f"   Income records : {sum(1 for r in records if r['type'] == 'INCOME')}")
    print(f"   Expense records: {sum(1 for r in records if r['type'] == 'EXPENSE')}")
    print(f"   Total income   : ₹{income_total:,.2f}")
    print(f"   Total expense  : ₹{expense_total:,.2f}")
    print(f"   Net balance    : ₹{income_total - expense_total:,.2f}")
    print("\n✅ Database seeded successfully!")
    print("\nTest credentials (all passwords: password123):")
    print("  admin@finance.com   → full access (ADMIN)")
    print("  analyst@finance.com → CAN_READ_ANALYTICS, CAN_EXPORT_REPORTS")
    print("  viewer@finance.com  → CAN_VIEW_RECORDS only")

    client.close()


if __name__ == "__main__":
    asyncio.run(seed())
