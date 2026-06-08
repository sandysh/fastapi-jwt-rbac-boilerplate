"""Scaffold a new domain: generate the domain + API files and wire them up.

Given a singular resource name it creates a full vertical slice that mirrors the
existing ``users`` / ``roles`` conventions::

    app/domains/<plural>/__init__.py
    app/domains/<plural>/models.py        # SQLAlchemy model
    app/domains/<plural>/service.py       # CRUD data-access functions
    app/api/<plural>/__init__.py
    app/api/<plural>/schemas.py           # Read / Create / Update models
    app/api/<plural>/dependencies.py      # get_<singular>_or_404
    app/api/<plural>/router.py            # permission-guarded CRUD router

It also registers the model in ``app/domains/models.py`` and includes the router
in ``app/api/router.py`` (both idempotent).

Examples
--------
    python -m scripts.create_domain product
    python -m scripts.create_domain category --plural categories

After scaffolding:
    uv run alembic revision --autogenerate -m "add <plural> table"
    uv run alembic upgrade head
    uv run python -m scripts.create_permissions <plural> --grant-to <role>
"""

import argparse
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# --- File templates (tokens are replaced with the concrete names) ---

MODEL_TEMPLATE = '''from datetime import datetime

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class __CLASS__(Base):
    __tablename__ = "__PLURAL__"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )
'''

SERVICE_TEMPLATE = '''from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.__PLURAL__.models import __CLASS__


async def list___PLURAL__(session: AsyncSession) -> list[__CLASS__]:
    result = await session.execute(select(__CLASS__).order_by(__CLASS__.id))
    return list(result.scalars().all())


async def get___SINGULAR__(session: AsyncSession, __SINGULAR___id: int) -> __CLASS__ | None:
    result = await session.execute(
        select(__CLASS__).where(__CLASS__.id == __SINGULAR___id)
    )
    return result.scalar_one_or_none()


async def create___SINGULAR__(session: AsyncSession, *, name: str) -> __CLASS__:
    obj = __CLASS__(name=name)
    session.add(obj)
    await session.flush()
    await session.refresh(obj)
    return obj


async def update___SINGULAR__(
    session: AsyncSession, obj: __CLASS__, *, name: str | None = None
) -> __CLASS__:
    if name is not None:
        obj.name = name
    await session.flush()
    await session.refresh(obj)
    return obj


async def delete___SINGULAR__(session: AsyncSession, obj: __CLASS__) -> None:
    await session.delete(obj)
    await session.flush()
'''

SCHEMAS_TEMPLATE = '''from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class __CLASS__Read(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime
    updated_at: datetime


class __CLASS__Create(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class __CLASS__Update(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
'''

DEPENDENCIES_TEMPLATE = '''from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db
from app.domains.__PLURAL__ import service as __SINGULAR___service
from app.domains.__PLURAL__.models import __CLASS__


async def get___SINGULAR___or_404(
    __SINGULAR___id: int, session: AsyncSession = Depends(get_db)
) -> __CLASS__:
    obj = await __SINGULAR___service.get___SINGULAR__(session, __SINGULAR___id)
    if obj is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="__CLASS__ not found"
        )
    return obj
'''

ROUTER_TEMPLATE = '''from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.__PLURAL__.dependencies import get___SINGULAR___or_404
from app.api.__PLURAL__.schemas import __CLASS__Create, __CLASS__Read, __CLASS__Update
from app.core.dependencies import get_db, require_permissions
from app.domains.__PLURAL__ import service as __SINGULAR___service
from app.domains.__PLURAL__.models import __CLASS__

router = APIRouter(prefix="/__PLURAL__", tags=["__PLURAL__"])


@router.get(
    "/",
    response_model=list[__CLASS__Read],
    dependencies=[Depends(require_permissions("__PLURAL__:read"))],
)
async def list___PLURAL__(session: AsyncSession = Depends(get_db)):
    return await __SINGULAR___service.list___PLURAL__(session)


@router.post(
    "/",
    response_model=__CLASS__Read,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions("__PLURAL__:create"))],
)
async def create___SINGULAR__(
    payload: __CLASS__Create, session: AsyncSession = Depends(get_db)
):
    return await __SINGULAR___service.create___SINGULAR__(session, name=payload.name)


@router.get(
    "/{__SINGULAR___id}",
    response_model=__CLASS__Read,
    dependencies=[Depends(require_permissions("__PLURAL__:read"))],
)
async def get___SINGULAR__(obj: __CLASS__ = Depends(get___SINGULAR___or_404)):
    return obj


@router.patch(
    "/{__SINGULAR___id}",
    response_model=__CLASS__Read,
    dependencies=[Depends(require_permissions("__PLURAL__:update"))],
)
async def update___SINGULAR__(
    payload: __CLASS__Update,
    obj: __CLASS__ = Depends(get___SINGULAR___or_404),
    session: AsyncSession = Depends(get_db),
):
    return await __SINGULAR___service.update___SINGULAR__(
        session, obj, name=payload.name
    )


@router.delete(
    "/{__SINGULAR___id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permissions("__PLURAL__:delete"))],
)
async def delete___SINGULAR__(
    obj: __CLASS__ = Depends(get___SINGULAR___or_404),
    session: AsyncSession = Depends(get_db),
):
    await __SINGULAR___service.delete___SINGULAR__(session, obj)
'''


def to_pascal(snake: str) -> str:
    return "".join(part.capitalize() for part in snake.split("_"))


def render(template: str, *, cls: str, singular: str, plural: str) -> str:
    # Order matters: replace longer/compound tokens are unaffected because each
    # token is unique. Tokens never contain another token as a substring.
    return (
        template.replace("__CLASS__", cls)
        .replace("__PLURAL__", plural)
        .replace("__SINGULAR__", singular)
    )


def write_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    print(f"  create {path.relative_to(PROJECT_ROOT)}")


def register_model(plural: str, cls: str) -> None:
    """Add the model import + __all__ entry to app/domains/models.py."""
    path = PROJECT_ROOT / "app" / "domains" / "models.py"
    content = path.read_text()
    import_line = f"from app.domains.{plural}.models import {cls}"
    if import_line in content:
        print(f"  skip   {path.relative_to(PROJECT_ROOT)} (already registered)")
        return

    lines = content.splitlines()
    last_import = max(
        i for i, ln in enumerate(lines) if ln.startswith("from app.domains.")
    )
    lines.insert(last_import + 1, import_line)
    # Re-sort the domain import block for tidiness.
    block = [ln for ln in lines if ln.startswith("from app.domains.")]
    block_sorted = sorted(block)
    out, replaced = [], False
    for ln in lines:
        if ln.startswith("from app.domains."):
            if not replaced:
                out.extend(block_sorted)
                replaced = True
        else:
            out.append(ln)

    text = "\n".join(out)
    names = re.search(r"__all__ = \[(.*?)\]", text, re.DOTALL)
    current = re.findall(r'"([^"]+)"', names.group(1)) if names else []
    new_all = sorted(set(current) | {cls})
    rendered = "__all__ = [" + ", ".join(f'"{n}"' for n in new_all) + "]"
    text = re.sub(r"__all__ = \[.*?\]", rendered, text, flags=re.DOTALL)
    path.write_text(text.rstrip("\n") + "\n")
    print(f"  update {path.relative_to(PROJECT_ROOT)} (registered {cls})")


def wire_router(plural: str) -> None:
    """Add the router import + include_router call to app/api/router.py."""
    path = PROJECT_ROOT / "app" / "api" / "router.py"
    content = path.read_text()
    import_line = f"from app.api.{plural}.router import router as {plural}_router"
    include_line = f"router.include_router({plural}_router)"
    if import_line in content:
        print(f"  skip   {path.relative_to(PROJECT_ROOT)} (already wired)")
        return

    lines = content.splitlines()
    last_import = max(
        i for i, ln in enumerate(lines) if ln.startswith("from app.api.")
    )
    lines.insert(last_import + 1, import_line)
    last_include = max(
        i for i, ln in enumerate(lines) if ln.startswith("router.include_router(")
    )
    lines.insert(last_include + 1, include_line)
    path.write_text("\n".join(lines).rstrip("\n") + "\n")
    print(f"  update {path.relative_to(PROJECT_ROOT)} (wired {plural}_router)")


def create_domain(singular: str, plural: str) -> None:
    cls = to_pascal(singular)
    domain_dir = PROJECT_ROOT / "app" / "domains" / plural
    api_dir = PROJECT_ROOT / "app" / "api" / plural
    if domain_dir.exists() or api_dir.exists():
        sys.exit(
            f"Refusing to overwrite: '{domain_dir.relative_to(PROJECT_ROOT)}' or "
            f"'{api_dir.relative_to(PROJECT_ROOT)}' already exists."
        )

    def r(tpl: str) -> str:
        return render(tpl, cls=cls, singular=singular, plural=plural)

    print(f"Scaffolding domain '{plural}' (model {cls}):")
    write_file(domain_dir / "__init__.py", "")
    write_file(domain_dir / "models.py", r(MODEL_TEMPLATE))
    write_file(domain_dir / "service.py", r(SERVICE_TEMPLATE))
    write_file(api_dir / "__init__.py", "")
    write_file(api_dir / "schemas.py", r(SCHEMAS_TEMPLATE))
    write_file(api_dir / "dependencies.py", r(DEPENDENCIES_TEMPLATE))
    write_file(api_dir / "router.py", r(ROUTER_TEMPLATE))

    register_model(plural, cls)
    wire_router(plural)

    print(
        "\nDone. Next steps:\n"
        f'    uv run alembic revision --autogenerate -m "add {plural} table"\n'
        "    uv run alembic upgrade head\n"
        f"    uv run python -m scripts.create_permissions {plural} --grant-to <role>"
    )


def cli() -> None:
    parser = argparse.ArgumentParser(description="Scaffold a new domain.")
    parser.add_argument("name", help="Singular resource name, e.g. 'product'")
    parser.add_argument(
        "--plural",
        help="Plural form for folders/table/route (default: <name>s)",
    )
    args = parser.parse_args()

    singular = args.name.strip().lower()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", singular):
        sys.exit("Name must be snake_case starting with a letter, e.g. 'blog_post'.")
    plural = (args.plural or f"{singular}s").strip().lower()
    create_domain(singular, plural)


if __name__ == "__main__":
    cli()
