from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.domains.roles.models import Role
from app.domains.users.models import User


async def list_users(session: AsyncSession) -> list[User]:
    result = await session.execute(select(User).order_by(User.id))
    return list(result.scalars().all())


async def get_user(session: AsyncSession, user_id: int) -> User | None:
    result = await session.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    result = await session.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def create_user(
    session: AsyncSession,
    *,
    email: str,
    password: str,
    full_name: str,
    is_superuser: bool = False,
    roles: list[Role] | None = None,
) -> User:
    user = User(
        email=email,
        password=hash_password(password),
        full_name=full_name,
        is_superuser=is_superuser,
        roles=roles or [],
    )
    session.add(user)
    await session.flush()
    await session.refresh(user)
    return user


async def authenticate(
    session: AsyncSession, *, email: str, password: str
) -> User | None:
    user = await get_user_by_email(session, email)
    if user is None or not verify_password(password, user.password):
        return None
    return user


async def update_user(
    session: AsyncSession,
    user: User,
    *,
    full_name: str | None = None,
    password: str | None = None,
    is_active: bool | None = None,
    is_superuser: bool | None = None,
) -> User:
    if full_name is not None:
        user.full_name = full_name
    if password is not None:
        user.password = hash_password(password)
    if is_active is not None:
        user.is_active = is_active
    if is_superuser is not None:
        user.is_superuser = is_superuser
    await session.flush()
    await session.refresh(user)
    return user


async def set_user_roles(
    session: AsyncSession, user: User, roles: list[Role]
) -> User:
    user.roles = roles
    await session.flush()
    await session.refresh(user)
    return user


async def delete_user(session: AsyncSession, user: User) -> None:
    await session.delete(user)
    await session.flush()
