import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.user import UserResponse


class TaskCreate(BaseModel):
    title: str = Field(max_length=255)
    description: str | None = None
    status: Literal["todo", "in_progress", "done"] = "todo"
    priority: Literal["low", "medium", "high", "urgent"] | None = None
    assignee_id: uuid.UUID | None = None
    due_date: date | None = None


class TaskUpdate(BaseModel):
    version: int
    title: str | None = Field(default=None, max_length=255)
    description: str | None = None
    status: Literal["todo", "in_progress", "done"] | None = None
    priority: Literal["low", "medium", "high", "urgent"] | None = None
    assignee_id: uuid.UUID | None = None
    due_date: date | None = None


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    title: str
    description: str | None = None
    status: str
    priority: str | None = None
    assignee_id: uuid.UUID | None = None
    assignee: UserResponse | None = None
    due_date: date | None = None
    version: int
    created_at: datetime
    updated_at: datetime


class TaskListParams(BaseModel):
    cursor: str | None = None
    limit: int = Field(default=20, ge=1, le=100)
    status: Literal["todo", "in_progress", "done"] | None = None
    assignee_id: uuid.UUID | None = None
    due_date_from: date | None = None
    due_date_to: date | None = None
    q: str | None = None
