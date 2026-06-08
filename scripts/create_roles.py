"""Seed roles. Defaults to the configured admin + default-user roles.

Examples
--------
    # creates the `admin` and `user` roles (from settings)
    python -m scripts.create_roles

    # custom role names
    python -m scripts.create_roles admin manager editor

Existing roles are left untouched, so the script is safe to re-run.
"""

import argparse
import asyncio

import app.domains.models  # noqa: F401  (register all ORM models on Base.metadata)
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.domains.roles import service as role_service


async def create_roles(names: list[str]) -> None:
    async with AsyncSessionLocal() as session:
        created = 0
        for name in names:
            name = name.strip()
            if not name:
                continue
            if await role_service.get_role_by_name(session, name):
                print(f"  skip   {name} (already exists)")
                continue
            await role_service.create_role(
                session, name=name, description=f"{name} role"
            )
            print(f"  create {name}")
            created += 1
        await session.commit()
        print(f"Done. {created} role(s) created.")


def cli() -> None:
    parser = argparse.ArgumentParser(description="Seed roles.")
    parser.add_argument(
        "names",
        nargs="*",
        help=f"Role names (default: {settings.admin_role}, {settings.default_user_role})",
    )
    args = parser.parse_args()
    names = args.names or [settings.admin_role, settings.default_user_role]
    asyncio.run(create_roles(names))


if __name__ == "__main__":
    cli()
