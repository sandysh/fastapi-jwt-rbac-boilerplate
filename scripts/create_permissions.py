"""Create CRUD permissions for one or more resources/models on the fly.

For each resource a permission ``<resource>:<action>`` is created for every
action (default: read, create, update, delete). Existing permissions are left
untouched, so the script is safe to re-run.

Examples
--------
    # posts:read, posts:create, posts:update, posts:delete
    python -m scripts.create_permissions posts

    # several resources at once
    python -m scripts.create_permissions posts comments invoices

    # custom action set
    python -m scripts.create_permissions posts --actions view,edit

    # also grant the new permissions to a role (e.g. admin)
    python -m scripts.create_permissions posts --grant-to admin
"""

import argparse
import asyncio

import app.domains.models  # noqa: F401  (register all ORM models on Base.metadata)
from app.core.database import AsyncSessionLocal
from app.domains.roles import service as role_service
from app.domains.roles.models import Permission

DEFAULT_ACTIONS = ["read", "create", "update", "delete"]


async def create_permissions(
    resources: list[str], actions: list[str], grant_to: str | None
) -> None:
    async with AsyncSessionLocal() as session:
        existing = {p.name for p in await role_service.list_permissions(session)}
        created: list[Permission] = []

        for resource in resources:
            resource = resource.strip().lower()
            if not resource:
                continue
            for action in actions:
                action = action.strip().lower()
                name = f"{resource}:{action}"
                if name in existing:
                    print(f"  skip   {name} (already exists)")
                    continue
                permission = Permission(
                    name=name, description=f"{action.capitalize()} {resource}"
                )
                session.add(permission)
                existing.add(name)
                created.append(permission)
                print(f"  create {name}")

        await session.flush()

        if grant_to and created:
            role = await role_service.get_role_by_name(session, grant_to)
            if role is None:
                raise SystemExit(f"Role '{grant_to}' not found; nothing granted.")
            role.permissions = [*role.permissions, *created]
            print(f"  granted {len(created)} permission(s) to role '{grant_to}'")

        await session.commit()
        print(f"Done. {len(created)} permission(s) created.")


def cli() -> None:
    parser = argparse.ArgumentParser(
        description="Create CRUD permissions for one or more resources."
    )
    parser.add_argument("resources", nargs="+", help="Resource/model name(s)")
    parser.add_argument(
        "--actions",
        default=",".join(DEFAULT_ACTIONS),
        help=f"Comma-separated actions (default: {','.join(DEFAULT_ACTIONS)})",
    )
    parser.add_argument(
        "--grant-to",
        metavar="ROLE",
        help="Also grant the created permissions to this role (e.g. admin)",
    )
    args = parser.parse_args()
    actions = [a for a in args.actions.split(",") if a.strip()]
    asyncio.run(create_permissions(args.resources, actions, args.grant_to))


if __name__ == "__main__":
    cli()
