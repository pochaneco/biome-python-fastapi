import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, NotFoundError
from app.models.organization_member import OrganizationMember
from app.models.user import User


class MemberService:
    async def list_members(
        self, org_id: uuid.UUID, db: AsyncSession
    ) -> list[OrganizationMember]:
        result = await db.execute(
            select(OrganizationMember)
            .where(OrganizationMember.organization_id == org_id)
            .options(selectinload(OrganizationMember.user))
        )
        return list(result.scalars().all())

    async def add_member(
        self, org_id: uuid.UUID, email: str, db: AsyncSession
    ) -> OrganizationMember:
        # Find user by email
        result = await db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if not user:
            raise NotFoundError(detail=f"User with email '{email}' not found")

        # Check if already a member
        result = await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == org_id,
                OrganizationMember.user_id == user.id,
            )
        )
        if result.scalar_one_or_none():
            raise ConflictError(detail="Already a member")

        # Create membership
        member = OrganizationMember(
            organization_id=org_id,
            user_id=user.id,
            role="member",
        )
        db.add(member)
        await db.commit()
        await db.refresh(member)

        # Eager load user for the returned member
        result = await db.execute(
            select(OrganizationMember)
            .where(OrganizationMember.id == member.id)
            .options(selectinload(OrganizationMember.user))
        )
        return result.scalar_one()

    async def update_role(
        self,
        org_id: uuid.UUID,
        user_id: uuid.UUID,
        role: str,
        db: AsyncSession,
    ) -> OrganizationMember:
        # Find membership
        result = await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == org_id,
                OrganizationMember.user_id == user_id,
            )
        )
        member = result.scalar_one_or_none()
        if not member:
            raise NotFoundError(detail="Membership not found")

        # If demoting from owner, ensure at least one owner remains
        if member.role == "owner" and role != "owner":
            owner_count = await self._count_owners(org_id, db)
            if owner_count <= 1:
                raise ConflictError(detail="Cannot remove the last owner")

        member.role = role
        await db.commit()
        await db.refresh(member)

        # Eager load user
        result = await db.execute(
            select(OrganizationMember)
            .where(OrganizationMember.id == member.id)
            .options(selectinload(OrganizationMember.user))
        )
        return result.scalar_one()

    async def remove_member(
        self, org_id: uuid.UUID, user_id: uuid.UUID, db: AsyncSession
    ) -> None:
        # Find membership
        result = await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == org_id,
                OrganizationMember.user_id == user_id,
            )
        )
        member = result.scalar_one_or_none()
        if not member:
            raise NotFoundError(detail="Membership not found")

        # If member is owner, ensure at least one owner remains
        if member.role == "owner":
            owner_count = await self._count_owners(org_id, db)
            if owner_count <= 1:
                raise ConflictError(detail="Cannot remove the last owner")

        await db.delete(member)
        await db.commit()

    async def _count_owners(self, org_id: uuid.UUID, db: AsyncSession) -> int:
        result = await db.execute(
            select(func.count())
            .select_from(OrganizationMember)
            .where(
                OrganizationMember.organization_id == org_id,
                OrganizationMember.role == "owner",
            )
        )
        return result.scalar_one()
