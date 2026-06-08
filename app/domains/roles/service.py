from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.roles.models import Permission, Role


async def list_roles(session: AsyncSession) -> list[Role]:
    result = await session.execute(select(Role).order_by(Role.id))
    return list(result.scalars().all())


async def get_role(session: AsyncSession, role_id: int) -> Role | None:
    result = await session.execute(select(Role).where(Role.id == role_id))
    return result.scalar_one_or_none()


async def get_role_by_name(session: AsyncSession, name: str) -> Role | None:
    result = await session.execute(select(Role).where(Role.name == name))
    return result.scalar_one_or_none()


async def list_permissions(session: AsyncSession) -> list[Permission]:
    result = await session.execute(select(Permission).order_by(Permission.id))
    return list(result.scalars().all())


async def get_permissions_by_ids(
    session: AsyncSession, permission_ids: list[int]
) -> list[Permission]:
    if not permission_ids:
        return []
    result = await session.execute(
        select(Permission).where(Permission.id.in_(permission_ids))
    )
    return list(result.scalars().all())


async def get_roles_by_ids(session: AsyncSession, role_ids: list[int]) -> list[Role]:
    if not role_ids:
        return []
    result = await session.execute(select(Role).where(Role.id.in_(role_ids)))
    return list(result.scalars().all())


async def create_role(
    session: AsyncSession,
    *,
    name: str,
    description: str | None = None,
    permissions: list[Permission] | None = None,
) -> Role:
    role = Role(name=name, description=description, permissions=permissions or [])
    session.add(role)
    await session.flush()
    await session.refresh(role)
    return role


async def update_role(
    session: AsyncSession,
    role: Role,
    *,
    name: str | None = None,
    description: str | None = None,
    permissions: list[Permission] | None = None,
) -> Role:
    if name is not None:
        role.name = name
    if description is not None:
        role.description = description
    if permissions is not None:
        role.permissions = permissions
    await session.flush()
    await session.refresh(role)
    return role


async def delete_role(session: AsyncSession, role: Role) -> None:
    await session.delete(role)
    await session.flush()
