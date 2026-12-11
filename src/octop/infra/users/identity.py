"""User identity primitives."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Literal

AccountTier = Literal["super_admin", "admin", "member"]


class Role(StrEnum):
    """Built-in role-template public ids (also stored on ``users.role``).

    ``user`` remains a legacy spelling of ``member``. Unmigrated ``admin`` is the
    old full administrator and is presented as ``super_admin`` until
    ``migrate.py`` has created the ``super_admin`` template. After that, stored
    ``admin`` is the middle tier.
    """

    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    MEMBER = "member"
    USER = "user"


def effective_role(role: str, *, legacy_admin_is_super: bool) -> str:
    """Return the role id routes and permission checks should see.

    ``user`` is always the pre-tier member id. ``admin`` is the pre-tier
    super administrator only while the ``super_admin`` template does not
    exist yet (``legacy_admin_is_super``). Custom ULID ids pass through.
    """
    if role == Role.USER:
        return Role.MEMBER
    if role == Role.ADMIN and legacy_admin_is_super:
        return Role.SUPER_ADMIN
    return role


def tier_of(role: str) -> AccountTier | None:
    """Builtin tier for an already-normalized role. Custom ids return ``None``."""
    if role == Role.SUPER_ADMIN:
        return "super_admin"
    if role == Role.ADMIN:
        return "admin"
    if role in {Role.MEMBER, Role.USER}:
        return "member"
    return None


def is_super_admin_role(role: str) -> bool:
    return role == Role.SUPER_ADMIN


def is_admin_tier_role(role: str) -> bool:
    return tier_of(role) in {"super_admin", "admin"}


@dataclass
class User:
    id: int
    username: str
    role: str  # normalized: super_admin | admin | member | custom ULID
    display_name: str | None
    locale: str = "zh"
    permissions: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return self.display_name or self.username

    @property
    def is_admin(self) -> bool:
        """Full permission bypass. Only the super-admin tier."""
        return is_super_admin_role(self.role)

    @property
    def is_admin_tier(self) -> bool:
        """Middle admin or super admin. Custom templates are not included."""
        return is_admin_tier_role(self.role)
