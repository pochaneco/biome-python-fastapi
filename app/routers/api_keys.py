import uuid

from fastapi import APIRouter

from app.core.dependencies import CurrentUser, DbSession, OrgDep
from app.schemas.api_key import (
    ApiKeyCreate,
    ApiKeyCreatedResponse,
    ApiKeyResponse,
)
from app.services.api_key import ApiKeyService

router = APIRouter(
    prefix="/organizations/{org_slug}/api-keys",
    tags=["API Keys"],
)

service = ApiKeyService()


@router.get("/", response_model=list[ApiKeyResponse])
async def list_api_keys(
    org: OrgDep,
    db: DbSession,
) -> list[ApiKeyResponse]:
    keys = await service.list_keys(org.id, db)
    return [ApiKeyResponse.model_validate(k) for k in keys]


@router.post("/", response_model=ApiKeyCreatedResponse, status_code=201)
async def create_api_key(
    data: ApiKeyCreate,
    user: CurrentUser,
    org: OrgDep,
    db: DbSession,
) -> ApiKeyCreatedResponse:
    api_key, full_key = await service.create(org.id, user.id, data, db)
    return ApiKeyCreatedResponse(
        id=api_key.id,
        name=api_key.name,
        key=full_key,
        key_prefix=api_key.key_prefix,
        scope=api_key.scope,
        expires_at=api_key.expires_at,
        created_at=api_key.created_at,
    )


@router.delete("/{api_key_id}", status_code=204)
async def revoke_api_key(
    api_key_id: uuid.UUID,
    org: OrgDep,
    db: DbSession,
) -> None:
    await service.revoke(org.id, api_key_id, db)
