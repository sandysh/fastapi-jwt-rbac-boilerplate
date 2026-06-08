from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import settings
from app.core.database import Base
from app.domains.roles.models import Role, user_roles


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now
    )

    roles: Mapped[list[Role]] = relationship(
        secondary=user_roles, back_populates="users", lazy="selectin"
    )

    @property
    def role_names(self) -> set[str]:
        return {role.name for role in self.roles}

    @property
    def permission_names(self) -> set[str]:
        """Flattened set of permission names granted via the user's roles.

        Requires ``roles`` (and their permissions) to be loaded; both use
        ``lazy="selectin"`` so this is safe in async contexts.
        """
        return {perm.name for role in self.roles for perm in role.permissions}

    @property
    def is_admin(self) -> bool:
        """Whether the user bypasses permission checks.

        True for superusers and for anyone holding the configured admin role,
        which therefore never needs explicit permissions assigned.
        """
        return self.is_superuser or settings.admin_role in self.role_names

    def has_permission(self, permission: str) -> bool:
        return self.is_admin or permission in self.permission_names
