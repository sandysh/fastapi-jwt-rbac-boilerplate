import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth.schemas import LoginRequest, RefreshRequest, Token, UserRegister
from app.api.users.schemas import UserRead
from app.core.config import settings
from app.core.dependencies import get_current_active_user, get_db
from app.core.security import (
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from app.domains.roles import service as role_service
from app.domains.users import service as user_service
from app.domains.users.models import User

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register", response_model=UserRead, status_code=status.HTTP_201_CREATED
)
async def register(payload: UserRegister, session: AsyncSession = Depends(get_db)):
    if await user_service.get_user_by_email(session, payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already registered"
        )
    default_role = await role_service.get_role_by_name(
        session, settings.default_user_role
    )
    return await user_service.create_user(
        session,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        roles=[default_role] if default_role else [],
    )


@router.post("/login", response_model=Token)
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_db)):
    user = await user_service.authenticate(
        session, email=payload.email, password=payload.password
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user"
        )
    return Token(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )


@router.post("/refresh", response_model=Token)
async def refresh(payload: RefreshRequest, session: AsyncSession = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid refresh token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        claims = decode_token(payload.refresh_token)
        if claims.get("type") != REFRESH_TOKEN_TYPE:
            raise credentials_exception
        user_id = int(claims["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise credentials_exception

    user = await user_service.get_user(session, user_id)
    if user is None or not user.is_active:
        raise credentials_exception
    return Token(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
    )


@router.get("/me", response_model=UserRead)
async def me(current_user: User = Depends(get_current_active_user)):
    return current_user
