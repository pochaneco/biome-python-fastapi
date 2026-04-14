import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.core.dependencies import CurrentUser, DbSession, OrgDep
from app.schemas.task import (
    TaskCreate,
    TaskListParams,
    TaskResponse,
    TaskUpdate,
)
from app.services.task import TaskService

router = APIRouter(
    prefix="/organizations/{org_slug}/tasks",
    tags=["Tasks"],
)

task_service = TaskService()


@router.get("/")
async def list_tasks(
    org: OrgDep,
    user: CurrentUser,
    db: DbSession,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    status: Annotated[str | None, Query()] = None,
    assignee_id: Annotated[uuid.UUID | None, Query()] = None,
    due_date_from: Annotated[date | None, Query()] = None,
    due_date_to: Annotated[date | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
) -> dict:
    params = TaskListParams(
        cursor=cursor,
        limit=limit,
        status=status,
        assignee_id=assignee_id,
        due_date_from=due_date_from,
        due_date_to=due_date_to,
        q=q,
    )
    items, next_cursor, has_more = await task_service.list_tasks(org.id, params, db)
    return {
        "items": [TaskResponse.model_validate(item) for item in items],
        "pagination": {
            "next_cursor": next_cursor,
            "has_more": has_more,
        },
    }


@router.post("/", response_model=TaskResponse, status_code=201)
async def create_task(
    data: TaskCreate,
    response: Response,
    org: OrgDep,
    user: CurrentUser,
    db: DbSession,
) -> TaskResponse:
    task = await task_service.create(org.id, data, db)
    response.headers["Location"] = f"/api/v1/organizations/{org.slug}/tasks/{task.id}"
    return TaskResponse.model_validate(task)


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: uuid.UUID,
    org: OrgDep,
    user: CurrentUser,
    db: DbSession,
) -> TaskResponse:
    task = await task_service.get(org.id, task_id, db)
    return TaskResponse.model_validate(task)


@router.put("/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: uuid.UUID,
    data: TaskUpdate,
    org: OrgDep,
    user: CurrentUser,
    db: DbSession,
) -> TaskResponse:
    task = await task_service.update(org.id, task_id, data, db)
    return TaskResponse.model_validate(task)


@router.delete("/{task_id}", status_code=204)
async def delete_task(
    task_id: uuid.UUID,
    org: OrgDep,
    user: CurrentUser,
    db: DbSession,
) -> None:
    await task_service.soft_delete(org.id, task_id, db)
