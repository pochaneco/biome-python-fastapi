from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import (
    ProblemDetailError,
    problem_detail_handler,
    request_validation_handler,
)


def create_app() -> FastAPI:
    settings = get_settings()

    application = FastAPI(
        title="Biome API",
        version="1.0.0",
        docs_url="/docs",
        openapi_url="/openapi.json",
    )

    # CORS
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-Organization-Id"],
    )

    # Exception handlers
    application.add_exception_handler(
        ProblemDetailError,
        problem_detail_handler,  # type: ignore[arg-type]
    )
    application.add_exception_handler(
        RequestValidationError,
        request_validation_handler,  # type: ignore[arg-type]
    )

    # Health check (outside /api/v1 prefix)
    @application.get("/health", tags=["System"])
    async def health_check() -> dict[str, str]:
        return {"status": "ok"}

    # Routers
    from app.routers.api_keys import router as api_keys_router
    from app.routers.auth import router as auth_router
    from app.routers.members import router as members_router
    from app.routers.organizations import router as organizations_router
    from app.routers.tasks import router as tasks_router

    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(organizations_router, prefix="/api/v1")
    application.include_router(members_router, prefix="/api/v1")
    application.include_router(tasks_router, prefix="/api/v1")
    application.include_router(api_keys_router, prefix="/api/v1")

    return application


app = create_app()
