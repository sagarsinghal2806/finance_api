"""
Role-Based Access Control (RBAC) middleware — Permission-first design.

Why permission-based RBAC over simple role checks?
----------------------------------------------------
A role like "ANALYST" is a coarse label that bundles many capabilities.
As a system grows, you inevitably add edge cases: an Analyst who can export
but not edit, a Senior Viewer who can read analytics but not raw records.
Modelling these as new roles explodes the role matrix.

Permission strings (e.g. CAN_EDIT_RECORDS) are atomic capabilities.
Each route declares *exactly* the permission it needs. User profiles carry
a list of permissions. The RBAC check is a single O(k) set membership test.
This makes the privilege model self-documenting, diff-friendly, and trivially
extensible — adding a new capability never requires a schema migration.

The `ADMIN` permission acts as a wildcard: it implicitly satisfies any
specific permission check, maintaining a superuser escape hatch without
embedding special logic in every route.
"""

from typing import Any

from fastapi import Depends, HTTPException, status

from middleware.auth import get_current_user


def require_permission(required_permission: str):
    """
    FastAPI dependency factory for granular permission checks.

    Usage::

        @router.post("/records")
        async def create_record(
            user: dict = Depends(require_permission("CAN_EDIT_RECORDS"))
        ):
            ...

    The returned dependency:
    1. Delegates to `get_current_user` to authenticate the bearer token.
    2. Checks if the user holds either the *exact* permission requested
       or the wildcard "ADMIN" permission.
    3. Returns the user context dict so route handlers can access
       `user["id"]`, `user["email"]`, etc. without a second DB call.

    Args:
        required_permission: The specific permission string this endpoint requires.

    Returns:
        A FastAPI dependency callable that yields the authenticated user context.
    """

    async def permission_checker(
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        user_permissions: list[str] = current_user.get("permissions", [])

        has_admin = "ADMIN" in user_permissions
        has_specific = required_permission in user_permissions

        if not (has_admin or has_specific):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Forbidden: requires '{required_permission}' permission.",
            )

        return current_user

    return permission_checker
