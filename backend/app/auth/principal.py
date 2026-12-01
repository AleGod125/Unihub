"""The authenticated user, their current roles, permissions and scope."""
from __future__ import annotations

from dataclasses import dataclass

from ..models import RoleAssignment, User
from .permissions import permissions_for
from .scope import Scope


@dataclass
class Principal:
    user: User
    roles: list[RoleAssignment]
    permissions: frozenset[str]
    scope: Scope

    @classmethod
    def for_user(cls, user: User) -> Principal:
        current = [r for r in user.roles if r.is_current]
        return cls(
            user=user,
            roles=current,
            permissions=permissions_for([r.role for r in current]),
            scope=Scope.from_assignments(user.university_id, current, user.profile_id),
        )

    @property
    def role_names(self) -> list[str]:
        order = ["admin", "rector", "decano", "director", "profesor", "estudiante", "admisiones"]
        return sorted({r.role for r in self.roles}, key=order.index)

    def can(self, permission: str) -> bool:
        return permission in self.permissions
