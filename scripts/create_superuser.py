"""Create (or promote) a superuser. Run after applying migrations:

    python -m scripts.create_superuser --email admin@example.com --password secret123

The superuser is always assigned the configured admin role (``settings.admin_role``,
default ``admin``). That role must be seeded first; if it is missing the script
exits and prints the command to create it. Omit flags to be prompted interactively.
"""

import argparse
import asyncio
import getpass

import app.domains.models  # noqa: F401  (register all ORM models on Base.metadata)
from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.domains.roles import service as role_service
from app.domains.users import service as user_service


async def main(email: str, password: str, full_name: str) -> None:
    async with AsyncSessionLocal() as session:
        admin_role = await role_service.get_role_by_name(session, settings.admin_role)
        if admin_role is None:
            raise SystemExit(
                f"Role '{settings.admin_role}' not found. Seed roles first:\n"
                f"    uv run python -m scripts.create_roles"
            )

        existing = await user_service.get_user_by_email(session, email)
        if existing is not None:
            await user_service.update_user(
                session, existing, password=password, is_superuser=True
            )
            if settings.admin_role not in {r.name for r in existing.roles}:
                await user_service.set_user_roles(
                    session, existing, [*existing.roles, admin_role]
                )
            await session.commit()
            print(
                f"Promoted existing user {email} to superuser "
                f"with the '{settings.admin_role}' role."
            )
            return

        await user_service.create_user(
            session,
            email=email,
            password=password,
            full_name=full_name,
            is_superuser=True,
            roles=[admin_role],
        )
        await session.commit()
        print(f"Created superuser {email} with the '{settings.admin_role}' role.")


def cli() -> None:
    parser = argparse.ArgumentParser(description="Create a superuser")
    parser.add_argument("--email")
    parser.add_argument("--password")
    parser.add_argument("--full-name", default="Administrator")
    args = parser.parse_args()

    email = args.email or input("Email: ")
    password = args.password or getpass.getpass("Password: ")
    asyncio.run(main(email, password, args.full_name))


if __name__ == "__main__":
    cli()
