"""
Authentication middleware.

Implements JWT-based authentication using FastAPI's `OAuth2PasswordBearer`
scheme. Tokens are signed with HS256. The `get_current_user` dependency
decodes the token and returns a lightweight user context dict used
downstream by the RBAC layer.

Token payload structure:
    {
        "sub":         <user_id>,
        "email":       <user_email>,
        "permissions": [<permission_string>, ...],
        "exp":         <unix_timestamp>
    }
"""

import os
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext

JWT_SECRET: str = os.getenv("JWT_SECRET", "supersecret-change-in-production")
JWT_ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS: int = 24

# Bcrypt context — handles hashing and verification
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# FastAPI will look for "Authorization: Bearer <token>" in request headers
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    """Return a bcrypt hash of the plaintext password."""
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Return True if *plain* matches the stored *hashed* password."""
    return pwd_context.verify(plain, hashed)


# ---------------------------------------------------------------------------
# JWT helpers
# ---------------------------------------------------------------------------

def create_access_token(payload: dict[str, Any]) -> str:
    """
    Sign and return a JWT access token.

    Adds an `exp` claim equal to now + ACCESS_TOKEN_EXPIRE_HOURS so
    tokens are automatically rejected after expiry.
    """
    to_encode = payload.copy()
    expire = datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS)
    to_encode["exp"] = expire
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)


# ---------------------------------------------------------------------------
# FastAPI dependency — injects current user into route handlers
# ---------------------------------------------------------------------------

async def get_current_user(token: str = Depends(oauth2_scheme)) -> dict[str, Any]:
    """
    Decode the bearer token and return the authenticated user context.

    Raises HTTP 401 if the token is missing, expired, or structurally
    invalid. This dependency is composed into `require_permission()` so
    routes never need to call it directly.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        user_id: str | None = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        return {
            "id": user_id,
            "email": payload.get("email"),
            "permissions": payload.get("permissions", []),
        }
    except JWTError:
        raise credentials_exception
