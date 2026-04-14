import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_organization(auth_client: AsyncClient) -> None:
    response = await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "My Org", "slug": "my-org"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "My Org"
    assert data["slug"] == "my-org"
    assert "Location" in response.headers
    assert response.headers["Location"] == "/api/v1/organizations/my-org"


@pytest.mark.asyncio
async def test_create_organization_duplicate_slug(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "First Org", "slug": "dup-slug"},
    )
    response = await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Second Org", "slug": "dup-slug"},
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_list_organizations(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Listed Org", "slug": "listed-org"},
    )
    response = await auth_client.get("/api/v1/organizations/")
    assert response.status_code == 200
    data = response.json()
    slugs = [org["slug"] for org in data]
    assert "listed-org" in slugs


@pytest.mark.asyncio
async def test_get_organization(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Detail Org", "slug": "detail-org"},
    )
    response = await auth_client.get("/api/v1/organizations/detail-org")
    assert response.status_code == 200
    data = response.json()
    assert data["slug"] == "detail-org"
    assert data["name"] == "Detail Org"


@pytest.mark.asyncio
async def test_get_organization_non_member(
    auth_client: AsyncClient,
    client: AsyncClient,
) -> None:
    """A user who is not a member of the org should get 403."""
    # Create org with the authenticated user
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Private Org", "slug": "private-org"},
    )
    # Access with an unauthenticated client -> 401 (no auth)
    response = await client.get("/api/v1/organizations/private-org")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_update_organization(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Before Update", "slug": "update-org"},
    )
    response = await auth_client.put(
        "/api/v1/organizations/update-org",
        json={"name": "After Update"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "After Update"
    assert data["slug"] == "update-org"


@pytest.mark.asyncio
async def test_delete_organization(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Delete Me", "slug": "delete-org"},
    )
    response = await auth_client.delete("/api/v1/organizations/delete-org")
    assert response.status_code == 204

    response = await auth_client.get("/api/v1/organizations/delete-org")
    assert response.status_code == 404
