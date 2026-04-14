import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_task(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Task Org", "slug": "task-org"},
    )
    response = await auth_client.post(
        "/api/v1/organizations/task-org/tasks/",
        json={"title": "My First Task", "status": "todo"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "My First Task"
    assert data["version"] == 1
    assert data["status"] == "todo"


@pytest.mark.asyncio
async def test_get_task(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Get Task Org", "slug": "get-task-org"},
    )
    create_resp = await auth_client.post(
        "/api/v1/organizations/get-task-org/tasks/",
        json={"title": "Fetch Me", "status": "todo", "priority": "high"},
    )
    task_id = create_resp.json()["id"]

    response = await auth_client.get(
        f"/api/v1/organizations/get-task-org/tasks/{task_id}"
    )
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == task_id
    assert data["title"] == "Fetch Me"
    assert data["priority"] == "high"


@pytest.mark.asyncio
async def test_update_task_optimistic_lock(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Lock Org", "slug": "lock-org"},
    )
    create_resp = await auth_client.post(
        "/api/v1/organizations/lock-org/tasks/",
        json={"title": "Lock Task"},
    )
    task_id = create_resp.json()["id"]

    response = await auth_client.put(
        f"/api/v1/organizations/lock-org/tasks/{task_id}",
        json={"version": 1, "title": "Updated Title"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["version"] == 2
    assert data["title"] == "Updated Title"


@pytest.mark.asyncio
async def test_update_task_conflict(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Conflict Org", "slug": "conflict-org"},
    )
    create_resp = await auth_client.post(
        "/api/v1/organizations/conflict-org/tasks/",
        json={"title": "Conflict Task"},
    )
    task_id = create_resp.json()["id"]

    # Send update with wrong version (task is at version=1, we send version=99)
    response = await auth_client.put(
        f"/api/v1/organizations/conflict-org/tasks/{task_id}",
        json={"version": 99, "title": "Bad Update"},
    )
    assert response.status_code == 409
    data = response.json()
    assert data["current_version"] == 1


@pytest.mark.asyncio
async def test_delete_task(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Del Task Org", "slug": "del-task-org"},
    )
    create_resp = await auth_client.post(
        "/api/v1/organizations/del-task-org/tasks/",
        json={"title": "Delete Me"},
    )
    task_id = create_resp.json()["id"]

    response = await auth_client.delete(
        f"/api/v1/organizations/del-task-org/tasks/{task_id}"
    )
    assert response.status_code == 204

    response = await auth_client.get(
        f"/api/v1/organizations/del-task-org/tasks/{task_id}"
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_tasks_pagination(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Page Org", "slug": "page-org"},
    )
    # Create 25 tasks
    for i in range(25):
        await auth_client.post(
            "/api/v1/organizations/page-org/tasks/",
            json={"title": f"Task {i}"},
        )

    # Fetch first page with limit=10
    response = await auth_client.get("/api/v1/organizations/page-org/tasks/?limit=10")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 10
    assert data["pagination"]["has_more"] is True
    assert data["pagination"]["next_cursor"] is not None

    # Fetch second page
    cursor = data["pagination"]["next_cursor"]
    response2 = await auth_client.get(
        f"/api/v1/organizations/page-org/tasks/?limit=10&cursor={cursor}"
    )
    assert response2.status_code == 200
    data2 = response2.json()
    assert len(data2["items"]) == 10

    # Verify no overlap between pages
    page1_ids = {item["id"] for item in data["items"]}
    page2_ids = {item["id"] for item in data2["items"]}
    assert page1_ids.isdisjoint(page2_ids)


@pytest.mark.asyncio
async def test_list_tasks_filter_status(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Filter Org", "slug": "filter-org"},
    )
    await auth_client.post(
        "/api/v1/organizations/filter-org/tasks/",
        json={"title": "Todo Task", "status": "todo"},
    )
    await auth_client.post(
        "/api/v1/organizations/filter-org/tasks/",
        json={"title": "Done Task", "status": "done"},
    )
    await auth_client.post(
        "/api/v1/organizations/filter-org/tasks/",
        json={"title": "In Progress Task", "status": "in_progress"},
    )

    response = await auth_client.get(
        "/api/v1/organizations/filter-org/tasks/?status=done"
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["title"] == "Done Task"
    assert data["items"][0]["status"] == "done"


@pytest.mark.asyncio
async def test_list_tasks_search(auth_client: AsyncClient) -> None:
    await auth_client.post(
        "/api/v1/organizations/",
        json={"name": "Search Org", "slug": "search-org"},
    )
    await auth_client.post(
        "/api/v1/organizations/search-org/tasks/",
        json={"title": "Alpha Feature"},
    )
    await auth_client.post(
        "/api/v1/organizations/search-org/tasks/",
        json={"title": "Beta Bug Fix"},
    )
    await auth_client.post(
        "/api/v1/organizations/search-org/tasks/",
        json={"title": "Alpha Improvement"},
    )

    response = await auth_client.get("/api/v1/organizations/search-org/tasks/?q=Alpha")
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2
    titles = [item["title"] for item in data["items"]]
    assert all("Alpha" in title for title in titles)
