"""Import all ORM models so they are registered on ``Base.metadata``.

Imported for its side effects by the FastAPI app and Alembic's env.py.
"""

from app.domains.roles.models import Permission, Role
from app.domains.users.models import User

__all__ = ["Permission", "Role", "User"]
