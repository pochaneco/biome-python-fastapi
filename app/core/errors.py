from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ProblemDetailError(Exception):
    def __init__(
        self,
        *,
        type_uri: str,
        title: str,
        status: int,
        detail: str = "",
        instance: str = "",
        extra: dict | None = None,
    ) -> None:
        self.type_uri = type_uri
        self.title = title
        self.status = status
        self.detail = detail
        self.instance = instance
        self.extra = extra or {}


class NotFoundError(ProblemDetailError):
    def __init__(self, detail: str = "Resource not found") -> None:
        super().__init__(
            type_uri="/problems/not-found",
            title="Not Found",
            status=404,
            detail=detail,
        )


class UnauthorizedError(ProblemDetailError):
    def __init__(self, detail: str = "Authentication required") -> None:
        super().__init__(
            type_uri="/problems/unauthorized",
            title="Unauthorized",
            status=401,
            detail=detail,
        )


class ForbiddenError(ProblemDetailError):
    def __init__(self, detail: str = "Permission denied") -> None:
        super().__init__(
            type_uri="/problems/forbidden",
            title="Forbidden",
            status=403,
            detail=detail,
        )


class ConflictError(ProblemDetailError):
    def __init__(
        self, detail: str = "Resource conflict", current_version: int | None = None
    ) -> None:
        extra = {}
        if current_version is not None:
            extra["current_version"] = current_version
        super().__init__(
            type_uri="/problems/conflict",
            title="Conflict",
            status=409,
            detail=detail,
            extra=extra,
        )


class RateLimitExceededError(ProblemDetailError):
    def __init__(self, retry_after: int = 60) -> None:
        super().__init__(
            type_uri="/problems/rate-limit-exceeded",
            title="Rate Limit Exceeded",
            status=429,
            detail="Too many requests",
            extra={"retry_after": retry_after},
        )


async def problem_detail_handler(
    request: Request, exc: ProblemDetailError
) -> JSONResponse:
    body: dict = {
        "type": exc.type_uri,
        "title": exc.title,
        "status": exc.status,
        "detail": exc.detail,
        "instance": str(request.url.path),
        **exc.extra,
    }
    headers = {}
    if exc.status == 429 and "retry_after" in exc.extra:
        headers["Retry-After"] = str(exc.extra["retry_after"])
    return JSONResponse(
        status_code=exc.status,
        content=body,
        media_type="application/problem+json",
        headers=headers or None,
    )


async def request_validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = []
    for err in exc.errors():
        field = ".".join(str(loc) for loc in err["loc"] if loc != "body")
        errors.append({"field": field, "message": err["msg"]})
    body = {
        "type": "/problems/validation-error",
        "title": "Validation Error",
        "status": 422,
        "detail": "Request validation failed",
        "instance": str(request.url.path),
        "errors": errors,
    }
    return JSONResponse(
        status_code=422,
        content=body,
        media_type="application/problem+json",
    )
