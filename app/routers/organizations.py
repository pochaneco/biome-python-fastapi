from fastapi import APIRouter, Response

from app.core.dependencies import CurrentUser, DbSession, OrgDep, OwnerOrgDep
from app.models.organization import Organization
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationResponse,
    OrganizationUpdate,
)
from app.services.organization import OrganizationService

router = APIRouter(prefix="/organizations", tags=["Organizations"])

service = OrganizationService()


@router.get("/", response_model=list[OrganizationResponse])
async def list_organizations(
    user: CurrentUser,
    db: DbSession,
) -> list[Organization]:
    return await service.list_user_organizations(user.id, db)


@router.post("/", response_model=OrganizationResponse, status_code=201)
async def create_organization(
    data: OrganizationCreate,
    response: Response,
    user: CurrentUser,
    db: DbSession,
) -> Organization:
    org = await service.create(data, user, db)
    response.headers["Location"] = f"/api/v1/organizations/{org.slug}"
    return org


@router.get("/{org_slug}", response_model=OrganizationResponse)
async def get_organization_detail(
    org: OrgDep,
) -> Organization:
    return org


@router.put("/{org_slug}", response_model=OrganizationResponse)
async def update_organization(
    data: OrganizationUpdate,
    org: OwnerOrgDep,
    db: DbSession,
) -> Organization:
    return await service.update(org, data, db)


@router.delete("/{org_slug}", status_code=204)
async def delete_organization(
    org: OwnerOrgDep,
    db: DbSession,
) -> None:
    await service.soft_delete(org, db)
