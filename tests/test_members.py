from collections.abc import Callable

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import create_access_token
from app.main import create_app
from app.models.user import User
from tests.conftest import get_test_settings


@pytest.mark.asyncio
async def test_list_members(auth_client: AsyncClient) -> None:
    """After org creation, listing members should show the creator as owner."""
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Members Org", "slug": "members-org"},
    )
    response = await auth_client.get("/api/v1/organizations/members-org/members/")
    assert response.status_code == 200
    members = response.json()
    assert len(members) >= 1
    roles = [m["role"] for m in members]
    assert "owner" in roles


@pytest.mark.asyncio
async def test_add_member(
    auth_client: AsyncClient,
    create_user: Callable[..., User],
    db_session: AsyncSession,
) -> None:
    """Add a second user by email; expect 201 with role=member."""
    second_user = await create_user(email="second@example.com", name="Second User")

    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Add Member Org", "slug": "add-member-org"},
    )
    response = await auth_client.post(
        "/api/v1/organizations/add-member-org/members/",
        json={"email": second_user.email},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["role"] == "member"
    assert data["user_id"] == str(second_user.id)


@pytest.mark.asyncio
async def test_add_member_not_found(auth_client: AsyncClient) -> None:
    """Adding a non-existent email should return 404."""
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Not Found Org", "slug": "not-found-org"},
    )
    response = await auth_client.post(
        "/api/v1/organizations/not-found-org/members/",
        json={"email": "nonexistent@example.com"},
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_add_member_duplicate(
    auth_client: AsyncClient,
    create_user: Callable[..., User],
) -> None:
    """Adding the same user twice should return 409."""
    dup_user = await create_user(email="duplicate@example.com", name="Dup User")

    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Dup Org", "slug": "dup-member-org"},
    )
    await auth_client.post(
        "/api/v1/organizations/dup-member-org/members/",
        json={"email": dup_user.email},
    )
    response = await auth_client.post(
        "/api/v1/organizations/dup-member-org/members/",
        json={"email": dup_user.email},
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_update_member_role(
    auth_client: AsyncClient,
    create_user: Callable[..., User],
) -> None:
    """Change a member's role to owner; expect 200."""
    user_to_promote = await create_user(
        email="promote@example.com", name="Promote User"
    )

    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Role Org", "slug": "role-org"},
    )
    await auth_client.post(
        "/api/v1/organizations/role-org/members/",
        json={"email": user_to_promote.email},
    )
    response = await auth_client.put(
        f"/api/v1/organizations/role-org/members/{user_to_promote.id}",
        json={"role": "owner"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["role"] == "owner"


@pytest.mark.asyncio
async def test_remove_last_owner(auth_client: AsyncClient) -> None:
    """Trying to remove the only owner should return 409."""
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Last Owner Org", "slug": "last-owner-org"},
    )
    # Get the members to find the owner's user_id
    members_resp = await auth_client.get(
        "/api/v1/organizations/last-owner-org/members/"
    )
    members = members_resp.json()
    owner = next(m for m in members if m["role"] == "owner")

    response = await auth_client.delete(
        f"/api/v1/organizations/last-owner-org/members/{owner['user_id']}"
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_non_owner_cannot_add(
    auth_client: AsyncClient,
    create_user: Callable[..., User],
    db_session: AsyncSession,
) -> None:
    """A member (non-owner) should not be able to add other members (403)."""
    member_user = await create_user(email="member-role@example.com", name="Member User")
    new_user = await create_user(email="new-invite@example.com", name="New Invite")

    # Create org and add the member_user as a regular member
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Non Owner Org", "slug": "non-owner-org"},
    )
    await auth_client.post(
        "/api/v1/organizations/non-owner-org/members/",
        json={"email": member_user.email},
    )

    # Build a client authenticated as the non-owner member
    access_token = create_access_token(member_user.id)
    app = create_app()
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db] = lambda: db_session

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://testserver",
        cookies={"access_token": access_token},
    ) as member_client:
        response = await member_client.post(
            "/api/v1/organizations/non-owner-org/members/",
            json={"email": new_user.email},
        )
        assert response.status_code == 403

    app.dependency_overrides.clear()
