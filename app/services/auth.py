from datetime import UTC, datetime, timedelta

from anyio import to_thread
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.user import User
from app.repositories.refresh_tokens import create_refresh_token, get_refresh_token_by_hash
from app.repositories.users import create_user, get_user_by_email
from app.schemas.auth import AccessTokenResponse, TokenResponse


class DuplicateEmailError(Exception):
    """Raised when email already exists"""


class InvalidCredentialsError(Exception):
    """Raised when login credentials are invalid"""


class InvalidRefreshTokenError(Exception):
    """Raised when refresh token is missing or expired or revoked"""


async def signup_user(session: AsyncSession, *, email: str, password: str) -> TokenResponse:
    normalized_email = _normalized_email(email)

    existing_user = await get_user_by_email(session, normalized_email)
    if existing_user is not None:
        raise DuplicateEmailError

    password_hash = await to_thread.run_sync(hash_password, password)

    try:
        user = await create_user(session, email=normalized_email, password_hash=password_hash)
    except IntegrityError as exc:
        await session.rollback()
        raise DuplicateEmailError from exc

    token_response = await _issue_token_pair(session, user)
    await session.commit()

    return token_response


async def login_user(session: AsyncSession, *, email: str, password: str) -> TokenResponse:
    normalized_email = _normalized_email(email)
    user = await get_user_by_email(session, normalized_email)

    if user is None:
        raise InvalidCredentialsError

    password_matches = await to_thread.run_sync(verify_password, password, user.password_hash)
    if not password_matches:
        raise InvalidCredentialsError

    token_response = await _issue_token_pair(session, user)
    await session.commit()

    return token_response


async def refresh_access_token(session: AsyncSession, refresh_token: str) -> AccessTokenResponse:
    token_hash = hash_refresh_token(refresh_token)
    stored_token = await get_refresh_token_by_hash(session, token_hash)

    if stored_token is None:
        raise InvalidRefreshTokenError

    now = datetime.now(UTC)

    if stored_token.expires_at <= now:
        raise InvalidRefreshTokenError

    if stored_token.revoked_at is not None:
        raise InvalidRefreshTokenError

    return AccessTokenResponse(
        access_token=create_access_token(str(stored_token.user_id)),
        expires_in=settings.access_token_ttl_minutes * 60,
    )


async def _issue_token_pair(session: AsyncSession, user: User) -> TokenResponse:
    refresh_token = generate_refresh_token()
    refresh_expires_at = datetime.now(UTC) + timedelta(days=settings.refresh_token_ttl_days)

    await create_refresh_token(
        session,
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_token),
        expires_at=refresh_expires_at,
    )

    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        refresh_token=refresh_token,
        expires_in=settings.access_token_ttl_minutes * 60,
    )


def _normalized_email(email: str) -> str:
    return email.strip().lower()
