from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.schemas.auth import LoginRequest, TokenPair, TokenRefreshRequest
from app.schemas.user import UserCreate, UserRead
from app.services.auth import authenticate_user, build_token_response, refresh_user_from_token, register_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenPair, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, session: AsyncSession = Depends(get_db)) -> TokenPair:
    user = await register_user(session, payload)
    return build_token_response(user)


@router.post("/login", response_model=TokenPair)
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_db)) -> TokenPair:
    user = await authenticate_user(session, payload.email, payload.password)
    return build_token_response(user)


@router.post("/refresh", response_model=TokenPair)
async def refresh_tokens(payload: TokenRefreshRequest, session: AsyncSession = Depends(get_db)) -> TokenPair:
    user = await refresh_user_from_token(session, payload.refresh_token)
    return build_token_response(user)


@router.get("/me", response_model=UserRead)
async def read_me(current_user=Depends(get_current_user)) -> UserRead:
    return current_user

