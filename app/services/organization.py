import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ConflictError, NotFoundError
from app.models.organization import Organization
from app.models.organization_member import OrganizationMember
from app.models.user import User
from app.schemas.organization import OrganizationCreate, OrganizationUpdate


class OrganizationService:
    async def list_user_organizations(
        self, user_id: uuid.UUID, db: AsyncSession
    ) -> list[Organization]:
        result = await db.execute(
            select(Organization)
            .join(
                OrganizationMember,
                OrganizationMember.organization_id == Organization.id,
            )
            .where(
                OrganizationMember.user_id == user_id,
                Organization.deleted_at.is_(None),
            )
        )
        return list(result.scalars().all())

    async def create(
        self, data: OrganizationCreate, user: User, db: AsyncSession
    ) -> Organization:
        # Check slug uniqueness
        existing = await db.execute(
            select(Organization).where(Organization.slug == data.slug)
        )
        if existing.scalar_one_or_none():
            raise ConflictError(
                detail=f"Organization slug '{data.slug}' already exists"
            )

        org = Organization(name=data.name, slug=data.slug)
        db.add(org)
        await db.flush()

        member = OrganizationMember(
            organization_id=org.id,
            user_id=user.id,
            role="owner",
        )
        db.add(member)
        await db.commit()
        await db.refresh(org)
        return org

    async def get_by_slug(self, slug: str, db: AsyncSession) -> Organization:
        result = await db.execute(
            select(Organization).where(
                Organization.slug == slug,
                Organization.deleted_at.is_(None),
            )
        )
        org = result.scalar_one_or_none()
        if not org:
            raise NotFoundError(detail=f"Organization '{slug}' not found")
        return org

    async def update(
        self, org: Organization, data: OrganizationUpdate, db: AsyncSession
    ) -> Organization:
        update_data = data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(org, field, value)
        await db.commit()
        await db.refresh(org)
        return org

    async def soft_delete(self, org: Organization, db: AsyncSession) -> None:
        org.deleted_at = datetime.now(UTC)
        await db.commit()
