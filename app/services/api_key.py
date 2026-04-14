import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NotFoundError
from app.core.security import generate_api_key
from app.models.api_key import ApiKey
from app.schemas.api_key import ApiKeyCreate


class ApiKeyService:
    async def list_keys(self, org_id: uuid.UUID, db: AsyncSession) -> list[ApiKey]:
        result = await db.execute(
            select(ApiKey).where(ApiKey.organization_id == org_id)
        )
        return list(result.scalars().all())

    async def create(
        self,
        org_id: uuid.UUID,
        user_id: uuid.UUID,
        data: ApiKeyCreate,
        db: AsyncSession,
    ) -> tuple[ApiKey, str]:
        full_key, prefix, key_hash = generate_api_key()

        settings = get_settings()
        expires_at = data.expires_at
        if expires_at is None:
            expires_at = datetime.now(UTC) + timedelta(
                days=settings.API_KEY_DEFAULT_EXPIRY
            )

        api_key = ApiKey(
            organization_id=org_id,
            user_id=user_id,
            name=data.name,
            key_prefix=prefix,
            key_hash=key_hash,
            scope=data.scope,
            expires_at=expires_at,
        )
        db.add(api_key)
        await db.commit()
        await db.refresh(api_key)
        return api_key, full_key

    async def revoke(
        self, org_id: uuid.UUID, key_id: uuid.UUID, db: AsyncSession
    ) -> None:
        result = await db.execute(
            select(ApiKey).where(
                ApiKey.id == key_id,
                ApiKey.organization_id == org_id,
            )
        )
        api_key = result.scalar_one_or_none()
        if not api_key:
            raise NotFoundError(detail="API key not found")

        api_key.revoked_at = datetime.now(UTC)
        await db.commit()
