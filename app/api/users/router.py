from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.users.schemas import UserCreate, UserRead, UserRolesUpdate, UserUpdate
from app.core.dependencies import get_db, require_permissions
from app.domains.roles import service as role_service
from app.domains.users import service as user_service

router = APIRouter(prefix="/users", tags=["users"])


async def _get_user_or_404(session: AsyncSession, user_id: int):
    user = await user_service.get_user(session, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )
    return user


@router.get(
    "/",
    response_model=list[UserRead],
    dependencies=[Depends(require_permissions("users:read"))],
)
async def list_users(session: AsyncSession = Depends(get_db)):
    return await user_service.list_users(session)


@router.post(
    "/",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions("users:create"))],
)
async def create_user(payload: UserCreate, session: AsyncSession = Depends(get_db)):
    if await user_service.get_user_by_email(session, payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already registered"
        )
    roles = await role_service.get_roles_by_ids(session, payload.role_ids)
    user = await user_service.create_user(
        session,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        is_superuser=payload.is_superuser,
        roles=roles,
    )
    if payload.is_active is False:
        user = await user_service.update_user(session, user, is_active=False)
    return user


@router.get(
    "/{user_id}",
    response_model=UserRead,
    dependencies=[Depends(require_permissions("users:read"))],
)
async def get_user(user_id: int, session: AsyncSession = Depends(get_db)):
    return await _get_user_or_404(session, user_id)


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    dependencies=[Depends(require_permissions("users:update"))],
)
async def update_user(
    user_id: int, payload: UserUpdate, session: AsyncSession = Depends(get_db)
):
    user = await _get_user_or_404(session, user_id)
    return await user_service.update_user(
        session,
        user,
        full_name=payload.full_name,
        password=payload.password,
        is_active=payload.is_active,
        is_superuser=payload.is_superuser,
    )


@router.put(
    "/{user_id}/roles",
    response_model=UserRead,
    dependencies=[Depends(require_permissions("users:update"))],
)
async def set_user_roles(
    user_id: int, payload: UserRolesUpdate, session: AsyncSession = Depends(get_db)
):
    user = await _get_user_or_404(session, user_id)
    roles = await role_service.get_roles_by_ids(session, payload.role_ids)
    return await user_service.set_user_roles(session, user, roles)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permissions("users:delete"))],
)
async def delete_user(user_id: int, session: AsyncSession = Depends(get_db)):
    user = await _get_user_or_404(session, user_id)
    await user_service.delete_user(session, user)
