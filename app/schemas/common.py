from pydantic import BaseModel


class FieldError(BaseModel):
    field: str
    message: str


class ProblemDetail(BaseModel):
    type: str
    title: str
    status: int
    detail: str = ""
    instance: str = ""
    errors: list[FieldError] | None = None


class PaginationMeta(BaseModel):
    next_cursor: str | None = None
    has_more: bool = False


class PaginatedResponse[T](BaseModel):
    items: list[T]
    pagination: PaginationMeta
