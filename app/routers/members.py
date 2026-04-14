import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_organization, require_owner
from app.models.organization import Organization
from app.schemas.member import MemberAdd, MemberResponse, MemberRoleUpdate
from app.services.member import MemberService

router = APIRouter(
    prefix="/organizations/{org_slug}/members",
    tags=["Members"],
)

_service = MemberService()

OrgDep = Annotated[Organization, Depends(get_organization)]
OwnerOrgDep = Annotated[Organization, Depends(require_owner)]
DbDep = Annotated[AsyncSession, Depends(get_db)]


@router.get("/", response_model=list[MemberResponse])
async def list_members(
    org: OrgDep,
    db: DbDep,
) -> list[MemberResponse]:
    members = await _service.list_members(org.id, db)
    return [MemberResponse.model_validate(m) for m in members]


@router.post("/", response_model=MemberResponse, status_code=201)
async def add_member(
    body: MemberAdd,
    org: OwnerOrgDep,
    db: DbDep,
) -> MemberResponse:
    member = await _service.add_member(org.id, body.email, db)
    return MemberResponse.model_validate(member)


@router.put("/{user_id}", response_model=MemberResponse)
async def update_member_role(
    user_id: uuid.UUID,
    body: MemberRoleUpdate,
    org: OwnerOrgDep,
    db: DbDep,
) -> MemberResponse:
    member = await _service.update_role(org.id, user_id, body.role, db)
    return MemberResponse.model_validate(member)


@router.delete("/{user_id}", status_code=204)
async def remove_member(
    user_id: uuid.UUID,
    org: OwnerOrgDep,
    db: DbDep,
) -> Response:
    await _service.remove_member(org.id, user_id, db)
    return Response(status_code=204)
