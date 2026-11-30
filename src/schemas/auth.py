import uuid
from dataclasses import dataclass
from datetime import datetime

from src.enums import Permission, UserRole

ROLE_PERMISSIONS: dict[UserRole, frozenset[Permission]] = {
    UserRole.USER: frozenset({Permission.RIDE_READ_OWN}),
    UserRole.DRIVER: frozenset({Permission.TRIP_OPERATE_OWN}),
}


@dataclass(frozen=True)
class AuthenticatedUser:
    """The authenticated caller, taken from a verified access token."""

    user_id: uuid.UUID
    role: UserRole

    @property
    def permissions(self) -> frozenset[Permission]:
        """Return the permissions granted by the caller's role."""
        return ROLE_PERMISSIONS.get(self.role, frozenset())

    def can(self, permission: Permission) -> bool:
        """Return whether the caller's role grants a permission."""
        return permission in self.permissions


@dataclass(frozen=True)
class IssuedAccessToken:
    """An encoded access token and its lifetime in seconds."""

    token: str
    expires_in: int


@dataclass(frozen=True)
class IssuedRefreshToken:
    """An encoded refresh token with the values persisted for it."""

    token: str
    token_id: uuid.UUID
    token_hash: bytes
    expires_datetime: datetime
    absolute_expires_datetime: datetime
