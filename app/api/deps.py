from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.db.session import AsyncSessionLocal
from app.models.enums import UserRole
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session


def _credentials_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )


async def _get_user_from_access_token(token: str, session: AsyncSession) -> User:
    credentials_error = _credentials_error()

    try:
        payload = decode_token(token)
    except ValueError as exc:
        raise credentials_error from exc

    if payload.get("type") != "access" or payload.get("sub") is None:
        raise credentials_error

    user = await session.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise credentials_error
    return user


async def get_current_user(token: str = Depends(oauth2_scheme), session: AsyncSession = Depends(get_db)) -> User:
    return await _get_user_from_access_token(token, session)


async def get_optional_current_user(
    token: str | None = Depends(optional_oauth2_scheme),
    session: AsyncSession = Depends(get_db),
) -> User | None:
    if not token:
        return None

    return await _get_user_from_access_token(token, session)


async def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Admin access required.",
    )
    if current_user.role != UserRole.ADMIN:
        raise credentials_error
    return current_user
