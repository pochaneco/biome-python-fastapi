import base64
import json
import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import ConflictError, NotFoundError
from app.models.task import Task
from app.schemas.task import TaskCreate, TaskListParams, TaskUpdate


def _encode_cursor(task: Task) -> str:
    payload = json.dumps(
        {"created_at": task.created_at.isoformat(), "id": str(task.id)}
    )
    return base64.urlsafe_b64encode(payload.encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    payload = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
    created_at = datetime.fromisoformat(payload["created_at"])
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=UTC)
    return created_at, uuid.UUID(payload["id"])


class TaskService:
    async def list_tasks(
        self,
        org_id: uuid.UUID,
        params: TaskListParams,
        db: AsyncSession,
    ) -> tuple[list[Task], str | None, bool]:
        query = (
            select(Task)
            .options(selectinload(Task.assignee))
            .where(Task.organization_id == org_id, Task.deleted_at.is_(None))
        )

        if params.status is not None:
            query = query.where(Task.status == params.status)
        if params.assignee_id is not None:
            query = query.where(Task.assignee_id == params.assignee_id)
        if params.due_date_from is not None:
            query = query.where(Task.due_date >= params.due_date_from)
        if params.due_date_to is not None:
            query = query.where(Task.due_date <= params.due_date_to)
        if params.q is not None:
            query = query.where(Task.title.ilike(f"%{params.q}%"))

        if params.cursor is not None:
            cursor_created_at, cursor_id = _decode_cursor(params.cursor)
            query = query.where(
                (Task.created_at, Task.id) < (cursor_created_at, cursor_id)
            )

        query = query.order_by(Task.created_at.desc(), Task.id.desc())
        query = query.limit(params.limit + 1)

        result = await db.execute(query)
        rows = list(result.scalars().all())

        has_more = len(rows) > params.limit
        items = rows[: params.limit]
        next_cursor: str | None = None
        if has_more and items:
            next_cursor = _encode_cursor(items[-1])

        return items, next_cursor, has_more

    async def create(
        self,
        org_id: uuid.UUID,
        data: TaskCreate,
        db: AsyncSession,
    ) -> Task:
        task = Task(
            organization_id=org_id,
            version=1,
            **data.model_dump(),
        )
        db.add(task)
        await db.commit()
        await db.refresh(task)

        # Eager load assignee
        result = await db.execute(
            select(Task).options(selectinload(Task.assignee)).where(Task.id == task.id)
        )
        return result.scalar_one()

    async def get(
        self,
        org_id: uuid.UUID,
        task_id: uuid.UUID,
        db: AsyncSession,
    ) -> Task:
        result = await db.execute(
            select(Task)
            .options(selectinload(Task.assignee))
            .where(
                Task.id == task_id,
                Task.organization_id == org_id,
                Task.deleted_at.is_(None),
            )
        )
        task = result.scalar_one_or_none()
        if not task:
            raise NotFoundError(detail=f"Task '{task_id}' not found")
        return task

    async def update(
        self,
        org_id: uuid.UUID,
        task_id: uuid.UUID,
        data: TaskUpdate,
        db: AsyncSession,
    ) -> Task:
        update_data = data.model_dump(exclude_unset=True, exclude={"version"})

        stmt = (
            update(Task)
            .where(
                Task.id == task_id,
                Task.organization_id == org_id,
                Task.deleted_at.is_(None),
                Task.version == data.version,
            )
            .values(**update_data, version=Task.version + 1)
        )
        result = await db.execute(stmt)

        if result.rowcount == 0:
            # Determine whether the task doesn't exist or it's a version conflict
            existing = await db.execute(
                select(Task).where(
                    Task.id == task_id,
                    Task.organization_id == org_id,
                    Task.deleted_at.is_(None),
                )
            )
            current_task = existing.scalar_one_or_none()
            if not current_task:
                raise NotFoundError(detail=f"Task '{task_id}' not found")
            raise ConflictError(
                detail="Version conflict",
                current_version=current_task.version,
            )

        await db.commit()

        # Fetch and return updated task with assignee loaded
        updated = await db.execute(
            select(Task).options(selectinload(Task.assignee)).where(Task.id == task_id)
        )
        return updated.scalar_one()

    async def soft_delete(
        self,
        org_id: uuid.UUID,
        task_id: uuid.UUID,
        db: AsyncSession,
    ) -> None:
        result = await db.execute(
            select(Task).where(
                Task.id == task_id,
                Task.organization_id == org_id,
                Task.deleted_at.is_(None),
            )
        )
        task = result.scalar_one_or_none()
        if not task:
            raise NotFoundError(detail=f"Task '{task_id}' not found")

        task.deleted_at = datetime.now(UTC)
        await db.commit()
