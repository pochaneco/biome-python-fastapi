import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.main import create_app
from tests.conftest import get_test_settings


@pytest.mark.asyncio
async def test_create_api_key(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Key Org", "slug": "key-org"},
    )
    response = await auth_client.post(
        "/api/v1/organizations/key-org/api-keys/",
        json={"name": "My Key", "scope": "read-write"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "My Key"
    assert data["key"].startswith("bm_")
    assert data["scope"] == "read-write"
    assert "key_prefix" in data


@pytest.mark.asyncio
async def test_list_api_keys(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "List Key Org", "slug": "list-key-org"},
    )
    await auth_client.post(
        "/api/v1/organizations/list-key-org/api-keys/",
        json={"name": "Listed Key", "scope": "read-only"},
    )

    response = await auth_client.get("/api/v1/organizations/list-key-org/api-keys/")
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    # key_hash should NOT be exposed in the list response
    for key_item in data:
        assert "key_hash" not in key_item


@pytest.mark.asyncio
async def test_revoke_api_key(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Revoke Key Org", "slug": "revoke-key-org"},
    )
    create_resp = await auth_client.post(
        "/api/v1/organizations/revoke-key-org/api-keys/",
        json={"name": "Revoke Me", "scope": "read-write"},
    )
    key_id = create_resp.json()["id"]

    response = await auth_client.delete(
        f"/api/v1/organizations/revoke-key-org/api-keys/{key_id}"
    )
    assert response.status_code == 204


@pytest.mark.asyncio
async def test_authenticate_with_api_key(
    auth_client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """Create an API key, then use it as a Bearer token to access orgs."""
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "API Auth Org", "slug": "api-auth-org"},
    )
    create_resp = await auth_client.post(
        "/api/v1/organizations/api-auth-org/api-keys/",
        json={"name": "Auth Key", "scope": "read-write"},
    )
    full_key = create_resp.json()["key"]

    # Use the API key as a Bearer token in a fresh client (no cookies)
    app = create_app()
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db] = lambda: db_session

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
        headers={"Authorization": f"Bearer {full_key}"},
    ) as api_client:
        response = await api_client.get("/api/v1/organizations/")
        assert response.status_code == 200

    app.dependency_overrides.clear()
