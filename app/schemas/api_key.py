import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ApiKeyCreate(BaseModel):
    name: str = Field(max_length=255)
    scope: Literal["read-only", "read-write", "admin"]
    expires_at: datetime | None = None


class ApiKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    user_id: uuid.UUID
    name: str
    key_prefix: str
    scope: str
    expires_at: datetime | None = None
    revoked_at: datetime | None = None
    last_used_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ApiKeyCreatedResponse(BaseModel):
    id: uuid.UUID
    name: str
    key: str
    key_prefix: str
    scope: str
    expires_at: datetime | None = None
    created_at: datetime
