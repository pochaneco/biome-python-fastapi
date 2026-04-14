from __future__ import annotations

import uuid
from collections.abc import Callable
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token, hash_token

if TYPE_CHECKING:
    from app.models.api_key import ApiKey
    from app.models.organization import Organization
    from app.models.user import User

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    request: Request,
    db: DbSession,
) -> User:
    from app.models.api_key import ApiKey
    from app.models.user import User

    # 1. Try cookie-based JWT auth
    token = request.cookies.get("access_token")
    if token:
        try:
            payload = decode_access_token(token)
            user_id = uuid.UUID(payload["sub"])
            result = await db.execute(select(User).where(User.id == user_id))
            user = result.scalar_one_or_none()
            if user:
                return user
        except Exception:
            pass
        raise UnauthorizedError(detail="Invalid or expired session")

    # 2. Try API key auth (Bearer token)
    auth_header = request.headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        bearer_token = auth_header[7:]
        key_hash = hash_token(bearer_token)
        prefix = bearer_token[:8]
        result = await db.execute(
            select(ApiKey)
            .options(selectinload(ApiKey.user))
            .where(
                ApiKey.key_prefix == prefix,
                ApiKey.key_hash == key_hash,
                ApiKey.revoked_at.is_(None),
            )
        )
        api_key = result.scalar_one_or_none()
        if api_key:
            from datetime import UTC, datetime

            if api_key.expires_at and api_key.expires_at < datetime.now(UTC):
                raise UnauthorizedError(detail="API key expired")
            api_key.last_used_at = datetime.now(UTC)
            await db.commit()
            request.state.api_key = api_key
            return api_key.user
        raise UnauthorizedError(detail="Invalid API key")

    raise UnauthorizedError()


CurrentUser = Annotated["User", Depends(get_current_user)]


async def get_organization(
    org_slug: str,
    request: Request,
    user: CurrentUser,
    db: DbSession,
) -> Organization:
    from app.models.organization import Organization
    from app.models.organization_member import OrganizationMember

    result = await db.execute(
        select(Organization).where(
            Organization.slug == org_slug,
            Organization.deleted_at.is_(None),
        )
    )
    org = result.scalar_one_or_none()
    if not org:
        from app.core.errors import NotFoundError

        raise NotFoundError(detail=f"Organization '{org_slug}' not found")

    membership = await db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id,
            OrganizationMember.user_id == user.id,
        )
    )
    member = membership.scalar_one_or_none()

    # API key auth: check org matches
    api_key: ApiKey | None = getattr(request.state, "api_key", None)
    if api_key:
        if api_key.organization_id != org.id:
            raise ForbiddenError(detail="API key does not belong to this organization")
    elif not member:
        raise ForbiddenError(detail="Not a member of this organization")

    request.state.membership = member
    return org


OrgDep = Annotated["Organization", Depends(get_organization)]


async def require_owner(
    request: Request,
    org: OrgDep,
    user: CurrentUser,
    db: DbSession,
) -> Organization:
    from app.models.organization_member import OrganizationMember

    result = await db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id,
            OrganizationMember.user_id == user.id,
            OrganizationMember.role == "owner",
        )
    )
    if not result.scalar_one_or_none():
        raise ForbiddenError(detail="Owner role required")
    return org


OwnerOrgDep = Annotated["Organization", Depends(require_owner)]

SCOPE_LEVELS = {"read-only": 0, "read-write": 1, "admin": 2}


def require_scope(min_scope: str) -> Callable:
    min_level = SCOPE_LEVELS[min_scope]

    async def _check(request: Request) -> None:
        api_key: ApiKey | None = getattr(request.state, "api_key", None)
        if api_key is None:
            return  # Session auth — no scope restriction
        key_level = SCOPE_LEVELS.get(api_key.scope, -1)
        if key_level < min_level:
            raise ForbiddenError(
                detail=f"API key scope '{api_key.scope}' "
                f"insufficient; '{min_scope}' or higher required"
            )

    return Depends(_check)
