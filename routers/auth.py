"""
Authentication router — user registration and JWT login.

These endpoints are publicly accessible (no auth dependency required).
Password hashing uses bcrypt via passlib. Tokens are signed HS256 JWTs
with a 24-hour expiry.
"""

from fastapi import APIRouter, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from config.database import get_db
from fastapi import Depends
from middleware.auth import create_access_token, hash_password, verify_password
from models.schemas import TokenResponse, UserCreate, UserLogin, UserPublic

import uuid
from datetime import datetime, timezone

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _get_db() -> AsyncIOMotorDatabase:
    return get_db()


@router.post("/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncIOMotorDatabase = Depends(_get_db)):
    """
    Register a new user account.

    Permissions can be supplied in the request body (e.g. during seeding).
    In production you would strip this field and assign permissions server-side.
    """
    existing = await db["users"].find_one({"email": payload.email})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered.",
        )

    now = datetime.now(timezone.utc)
    user_doc = {
        "_id": str(uuid.uuid4()),
        "email": payload.email,
        "password_hash": hash_password(payload.password),
        "name": payload.name,
        "permissions": payload.permissions,
        "created_at": now,
        "updated_at": now,
    }

    await db["users"].insert_one(user_doc)

    return UserPublic(
        id=user_doc["_id"],
        email=user_doc["email"],
        name=user_doc["name"],
        permissions=user_doc["permissions"],
        created_at=user_doc["created_at"],
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: AsyncIOMotorDatabase = Depends(_get_db)):
    """
    Authenticate and return a signed JWT access token.

    The token payload embeds the user's permission list so downstream
    RBAC checks never need an extra DB round-trip.
    """
    user = await db["users"].find_one({"email": payload.email})

    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token({
        "sub": user["_id"],
        "email": user["email"],
        "permissions": user["permissions"],
    })

    return TokenResponse(access_token=token)
