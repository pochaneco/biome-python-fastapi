import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr

from app.schemas.user import UserResponse


class MemberAdd(BaseModel):
    email: EmailStr


class MemberRoleUpdate(BaseModel):
    role: Literal["owner", "member"]


class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    user: UserResponse | None = None
    role: str
    created_at: datetime
    updated_at: datetime
