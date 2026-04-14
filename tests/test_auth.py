import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_google_redirect(client: AsyncClient) -> None:
    """GET /api/v1/auth/google should redirect to Google's OAuth page."""
    response = await client.get(
        "/api/v1/auth/google",
        follow_redirects=False,
    )
    assert response.status_code == 302
    location = response.headers["location"]
    assert "accounts.google.com" in location


@pytest.mark.asyncio
async def test_me_unauthorized(client: AsyncClient) -> None:
    """GET /api/v1/auth/me without auth should return 401."""
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_me_authenticated(auth_client: AsyncClient) -> None:
    """GET /api/v1/auth/me with a valid session should return user data."""
    response = await auth_client.get("/api/v1/auth/me")
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "auth@example.com"
    assert data["name"] == "Auth User"
    assert "id" in data


@pytest.mark.asyncio
async def test_logout(auth_client: AsyncClient) -> None:
    """POST /api/v1/auth/logout with auth should return 204."""
    response = await auth_client.post("/api/v1/auth/logout")
    assert response.status_code == 204
