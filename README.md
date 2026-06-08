# API Starter

A reusable **FastAPI** starter template with async SQLAlchemy, Alembic
migrations, JWT authentication (access + refresh tokens), and a role-based
access control (RBAC) domain.

## Stack

- **FastAPI** (async)
- **SQLAlchemy 2.0** (async) + **asyncpg** (PostgreSQL)
- **Alembic** for migrations
- **PyJWT** for tokens, **pwdlib** (Argon2) for password hashing
- **Pydantic v2** / **pydantic-settings**

## Project layout

```
app/
  api/                 # HTTP layer (routers + request/response schemas)
    auth/              #   register / login / refresh / me
    users/             #   admin user management
    roles/             #   role & permission management
    router.py          #   aggregates all routers under /api
  core/
    config.py          # settings (env-driven)
    database.py        # async engine + session factory + Base
    dependencies.py    # get_db, get_current_user, require_permissions(...)
    security.py        # password hashing + JWT helpers
  domains/             # business/data layer (models + services)
    users/
    roles/
    models.py          # imports every model so Alembic sees them
alembic/               # migration environment + versions
scripts/
  create_domain.py     # scaffold a new domain (models/service/router/...)
  create_roles.py      # seed roles (admin, user, ...)
  create_superuser.py  # bootstrap the first admin (requires the admin role)
  create_permissions.py# create CRUD permissions for a model on the fly
main.py                # FastAPI app entrypoint
```

The architecture separates the **API layer** (`app/api`) from the **domain
layer** (`app/domains`): routers handle HTTP and validation, services hold the
data-access/business logic.

## Setup

```bash
# 1. Install dependencies
uv sync

# 2. Configure environment (.env)
#    DATABASE_URL=postgresql+asyncpg://user:pass@localhost:5432/dbname
#    SECRET_KEY=<generate a long random string>
#    DEBUG=true

# 3. Apply migrations (creates the tables; no data is seeded)
uv run alembic upgrade head

# 4. Seed roles (creates the `admin` and `user` roles)
uv run python -m scripts.create_roles

# 5. Create the first superuser (assigned the admin role; bypasses all checks)
uv run python -m scripts.create_superuser --email admin@example.com --password change-me-now

# 6. (optional) Create permissions for your models
uv run python -m scripts.create_permissions posts comments

# 7. Run the app
uv run fastapi dev main.py
```

Interactive docs at http://localhost:8000/docs.

## Authentication

| Method | Path                 | Auth         | Description                          |
| ------ | -------------------- | ------------ | ------------------------------------ |
| POST   | `/api/auth/register` | public       | Self-signup; gets the `user` role    |
| POST   | `/api/auth/login`    | public       | Form login → access + refresh tokens |
| POST   | `/api/auth/refresh`  | refresh tok  | Exchange refresh for new tokens      |
| GET    | `/api/auth/me`       | access tok   | Current user profile                 |

`login` uses the OAuth2 password form (`username` field = email). Send the
access token as `Authorization: Bearer <token>` on protected routes.

## RBAC

- **Users** have many **Roles**; **Roles** have many **Permissions**.
- Permissions follow a `resource:action` convention (e.g. `users:read`).
- Endpoints are guarded with `Depends(require_permissions("users:read"))`.
- **Bypass:** `is_superuser` users *and* holders of the `admin` role (configurable
  via `ADMIN_ROLE`) skip all permission checks — the `admin` role never needs
  permissions assigned.

The migrations create the tables but **seed no data** — you create roles and
permissions yourself. A superuser, or any user with the `admin` role, works
immediately via the bypass. For non-admin roles, create the permissions the
built-in `users`/`roles` routers reference (`users:*`, `roles:*`) and grant them
as needed.

### Creating permissions on the fly

`scripts/create_permissions.py` generates `<resource>:<action>` permissions for
any model. Actions default to `read, create, update, delete` and the script is
idempotent (existing permissions are skipped):

```bash
# posts:read, posts:create, posts:update, posts:delete
uv run python -m scripts.create_permissions posts

# several models at once, and grant them all to an existing role
# (the `admin` role bypasses checks, so grant to a non-admin role like `editor`)
uv run python -m scripts.create_permissions posts comments invoices --grant-to editor

# custom action set
uv run python -m scripts.create_permissions invoices --actions view,edit
```

Create roles via the API (`POST /api/roles`) once you have a superuser, then
attach permissions with `--grant-to <role>` or `PATCH /api/roles/{id}`.
New registrations are assigned the role named by `default_user_role`
(default: `user`) if it exists; otherwise they start with no roles.

### Protecting a new endpoint

```python
from fastapi import Depends
from app.core.dependencies import require_permissions

@router.get("/", dependencies=[Depends(require_permissions("users:read"))])
async def list_things(): ...
```

## Adding a new domain

Use the scaffolder — it generates the full vertical slice and wires it up:

```bash
uv run python -m scripts.create_domain product
# --plural for irregular plurals:
uv run python -m scripts.create_domain category --plural categories
```

This creates `app/domains/<plural>/{models,service}.py` and
`app/api/<plural>/{router,schemas,dependencies}.py` (a permission-guarded CRUD
router), registers the model in `app/domains/models.py`, and includes the router
in `app/api/router.py`. Then:

```bash
uv run alembic revision --autogenerate -m "add <plural> table"
uv run alembic upgrade head
uv run python -m scripts.create_permissions <plural> --grant-to <role>
```

The generated model has a single `name` column as a starting point — edit it,
add your real columns, then generate the migration.
