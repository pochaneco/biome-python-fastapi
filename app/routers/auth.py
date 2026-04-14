from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.core.errors import UnauthorizedError
from app.models.user import User
from app.schemas.user import UserResponse
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["Auth"])

auth_service = AuthService()

CurrentUser = Annotated[User, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db)]


@router.get("/google")
async def google_login() -> RedirectResponse:
    """Initiate Google OAuth2 login flow."""
    redirect_url, state, code_verifier = auth_service.start_google_oauth()

    redirect = RedirectResponse(url=redirect_url, status_code=302)
    redirect.set_cookie(
        key="oauth_state",
        value=state,
        httponly=True,
        samesite="lax",
        max_age=600,
    )
    redirect.set_cookie(
        key="oauth_code_verifier",
        value=code_verifier,
        httponly=True,
        samesite="lax",
        max_age=600,
    )
    return redirect


@router.get("/google/callback")
async def google_callback(
    code: str,
    state: str,
    request: Request,
    db: DbSession,
) -> RedirectResponse:
    """Handle Google OAuth2 callback."""
    settings = get_settings()

    stored_state = request.cookies.get("oauth_state")
    code_verifier = request.cookies.get("oauth_code_verifier")

    if not stored_state or stored_state != state:
        raise UnauthorizedError(detail="OAuth state mismatch")
    if not code_verifier:
        raise UnauthorizedError(detail="Missing code verifier")

    user, access_token, refresh_token = await auth_service.handle_google_callback(
        code=code,
        state=state,
        code_verifier=code_verifier,
        db=db,
    )

    redirect = RedirectResponse(url=settings.FRONTEND_URL, status_code=302)

    redirect.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=settings.SESSION_TOKEN_TTL,
    )
    redirect.set_cookie(
        key="refresh_token",
        value=refresh_token,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=settings.REFRESH_TOKEN_TTL,
    )

    # Clean up OAuth flow cookies
    redirect.delete_cookie(key="oauth_state")
    redirect.delete_cookie(key="oauth_code_verifier")

    return redirect


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    response: Response,
    user: CurrentUser,
    db: DbSession,
) -> None:
    """Log out the current user by revoking the refresh token and clearing
    cookies."""
    refresh_token = request.cookies.get("refresh_token")
    if refresh_token:
        await auth_service.logout(refresh_token_value=refresh_token, db=db)

    response.delete_cookie(key="access_token", path="/")
    response.delete_cookie(key="refresh_token", path="/")


@router.post("/refresh", status_code=200)
async def refresh(
    request: Request,
    response: Response,
    db: DbSession,
) -> None:
    """Rotate the refresh token and issue a new access token."""
    settings = get_settings()

    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token:
        raise UnauthorizedError(detail="Missing refresh token")

    new_access_token, new_refresh_token = await auth_service.refresh_session(
        refresh_token_value=refresh_token, db=db
    )

    response.set_cookie(
        key="access_token",
        value=new_access_token,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=settings.SESSION_TOKEN_TTL,
    )
    response.set_cookie(
        key="refresh_token",
        value=new_refresh_token,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=settings.REFRESH_TOKEN_TTL,
    )


@router.get("/me")
async def get_me(
    user: CurrentUser,
    db: DbSession,
) -> UserResponse:
    """Return the currently authenticated user."""
    current_user = await auth_service.get_me(user_id=user.id, db=db)
    return UserResponse.model_validate(current_user)
