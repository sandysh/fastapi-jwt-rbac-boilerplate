from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.roles.schemas import PermissionRead, RoleCreate, RoleRead, RoleUpdate
from app.core.dependencies import get_db, require_permissions
from app.domains.roles import service as role_service

router = APIRouter(prefix="/roles", tags=["roles"])


@router.get(
    "/",
    response_model=list[RoleRead],
    dependencies=[Depends(require_permissions("roles:read"))],
)
async def list_roles(session: AsyncSession = Depends(get_db)):
    return await role_service.list_roles(session)


@router.post(
    "/",
    response_model=RoleRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions("roles:create"))],
)
async def create_role(payload: RoleCreate, session: AsyncSession = Depends(get_db)):
    if await role_service.get_role_by_name(session, payload.name):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Role name already exists"
        )
    permissions = await role_service.get_permissions_by_ids(
        session, payload.permission_ids
    )
    return await role_service.create_role(
        session,
        name=payload.name,
        description=payload.description,
        permissions=permissions,
    )


@router.get(
    "/{role_id}",
    response_model=RoleRead,
    dependencies=[Depends(require_permissions("roles:read"))],
)
async def get_role(role_id: int, session: AsyncSession = Depends(get_db)):
    role = await role_service.get_role(session, role_id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Role not found"
        )
    return role


@router.patch(
    "/{role_id}",
    response_model=RoleRead,
    dependencies=[Depends(require_permissions("roles:update"))],
)
async def update_role(
    role_id: int, payload: RoleUpdate, session: AsyncSession = Depends(get_db)
):
    role = await role_service.get_role(session, role_id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Role not found"
        )
    permissions = None
    if payload.permission_ids is not None:
        permissions = await role_service.get_permissions_by_ids(
            session, payload.permission_ids
        )
    return await role_service.update_role(
        session,
        role,
        name=payload.name,
        description=payload.description,
        permissions=permissions,
    )


@router.delete(
    "/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permissions("roles:delete"))],
)
async def delete_role(role_id: int, session: AsyncSession = Depends(get_db)):
    role = await role_service.get_role(session, role_id)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Role not found"
        )
    await role_service.delete_role(session, role)


permissions_router = APIRouter(prefix="/permissions", tags=["permissions"])


@permissions_router.get(
    "/",
    response_model=list[PermissionRead],
    dependencies=[Depends(require_permissions("roles:read"))],
)
async def list_permissions(session: AsyncSession = Depends(get_db)):
    return await role_service.list_permissions(session)
