import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import TokenError, get_access_token_subject
from app.db.session import get_session
from app.models.user import User
from app.repositories.users import get_user_by_id

bearer_scheme = HTTPBearer(auto_error=False)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
BearerCredentialsDep = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]


async def get_current_user(credentials: BearerCredentialsDep, session: SessionDep) -> User:
    if credentials is None:
        raise _unauthorized()

    try:
        user_id = uuid.UUID(get_access_token_subject(credentials.credentials))
    except (TokenError, ValueError):
        raise _unauthorized() from None

    user = await get_user_by_id(session, user_id)
    if user is None:
        raise _unauthorized()

    return user


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": "unauthorized", "message": "Missing or invalid access token"},
        headers={"WWW-Authenticate": "Bearer"},
    )
