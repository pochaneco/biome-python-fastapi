import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from jose import jwt as jose_jwt
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import NotFoundError, UnauthorizedError
from app.core.security import (
    create_access_token,
    generate_code_challenge,
    generate_code_verifier,
    generate_refresh_token,
    hash_token,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


class AuthService:
    def start_google_oauth(self) -> tuple[str, str, str]:
        """Generate OAuth parameters and return the Google redirect URL.

        Returns:
            (redirect_url, state, code_verifier)
        """
        settings = get_settings()
        state = uuid.uuid4().hex
        code_verifier = generate_code_verifier()
        code_challenge = generate_code_challenge(code_verifier)

        params = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
        redirect_url = f"{GOOGLE_AUTH_URL}?{urlencode(params)}"
        return redirect_url, state, code_verifier

    async def handle_google_callback(
        self,
        code: str,
        state: str,
        code_verifier: str,
        db: AsyncSession,
    ) -> tuple[User, str, str]:
        """Exchange the authorization code for tokens, upsert the user, and
        issue session tokens.

        Returns:
            (user, access_token, refresh_token)
        """
        settings = get_settings()

        # Exchange authorization code for tokens
        async with httpx.AsyncClient() as client:
            token_response = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "code_verifier": code_verifier,
                },
            )

        if token_response.status_code != 200:
            raise UnauthorizedError(detail="Failed to exchange authorization code")

        token_data = token_response.json()
        id_token = token_data.get("id_token")
        if not id_token:
            raise UnauthorizedError(detail="No id_token in token response")

        # Decode id_token without signature verification (trusting Google's TLS)
        claims = jose_jwt.get_unverified_claims(id_token)

        # Validate essential claims
        if claims.get("iss") not in (
            "accounts.google.com",
            "https://accounts.google.com",
        ):
            raise UnauthorizedError(detail="Invalid token issuer")
        if claims.get("aud") != settings.GOOGLE_CLIENT_ID:
            raise UnauthorizedError(detail="Invalid token audience")
        if not claims.get("email_verified"):
            raise UnauthorizedError(detail="Email not verified by Google")

        google_id: str = claims["sub"]
        email: str = claims["email"]
        name: str = claims.get("name", email)
        avatar_url: str | None = claims.get("picture")

        # Upsert user
        result = await db.execute(select(User).where(User.google_id == google_id))
        user = result.scalar_one_or_none()

        if user is None:
            user = User(
                email=email,
                name=name,
                avatar_url=avatar_url,
                google_id=google_id,
            )
            db.add(user)
            await db.flush()
        else:
            user.name = name
            user.avatar_url = avatar_url
            await db.flush()

        # Create tokens
        access_token = create_access_token(user.id)
        raw_refresh_token = generate_refresh_token()
        refresh_token_hash = hash_token(raw_refresh_token)

        refresh_token_record = RefreshToken(
            user_id=user.id,
            token_hash=refresh_token_hash,
            expires_at=datetime.now(UTC)
            + timedelta(seconds=settings.REFRESH_TOKEN_TTL),
        )
        db.add(refresh_token_record)
        await db.commit()
        await db.refresh(user)

        return user, access_token, raw_refresh_token

    async def refresh_session(
        self,
        refresh_token_value: str,
        db: AsyncSession,
    ) -> tuple[str, str]:
        """Rotate the refresh token and issue a new access token.

        Implements refresh-token reuse detection: if the presented token has
        already been consumed, all tokens for that user are revoked.

        Returns:
            (new_access_token, new_refresh_token)
        """
        settings = get_settings()
        token_hash = hash_token(refresh_token_value)

        result = await db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        token_record = result.scalar_one_or_none()

        if token_record is None:
            raise UnauthorizedError(detail="Invalid refresh token")

        # Reuse detection — if the token was already consumed, revoke all
        # tokens for the user to contain a potential leak.
        if token_record.used:
            await db.execute(
                delete(RefreshToken).where(RefreshToken.user_id == token_record.user_id)
            )
            await db.commit()
            raise UnauthorizedError(
                detail="Refresh token reuse detected; all sessions revoked"
            )

        if token_record.expires_at < datetime.now(UTC):
            await db.delete(token_record)
            await db.commit()
            raise UnauthorizedError(detail="Refresh token expired")

        # Mark current token as used
        token_record.used = True
        await db.flush()

        # Issue new refresh token
        raw_refresh_token = generate_refresh_token()
        new_token_record = RefreshToken(
            user_id=token_record.user_id,
            token_hash=hash_token(raw_refresh_token),
            expires_at=datetime.now(UTC)
            + timedelta(seconds=settings.REFRESH_TOKEN_TTL),
        )
        db.add(new_token_record)

        # Issue new access token
        access_token = create_access_token(token_record.user_id)

        await db.commit()

        return access_token, raw_refresh_token

    async def logout(
        self,
        refresh_token_value: str,
        db: AsyncSession,
    ) -> None:
        """Revoke a single refresh token."""
        token_hash = hash_token(refresh_token_value)

        result = await db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        token_record = result.scalar_one_or_none()

        if token_record is not None:
            await db.delete(token_record)
            await db.commit()

    async def get_me(
        self,
        user_id: uuid.UUID,
        db: AsyncSession,
    ) -> User:
        """Return the user for the given id, or raise NotFoundError."""
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            raise NotFoundError(detail="User not found")
        return user
