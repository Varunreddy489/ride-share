import uuid
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.enums import Permission, UserRole
from src.exceptions import ForbiddenException, UnauthorizedException
from src.schemas.auth import AuthenticatedUser
from src.services.token import TokenService, get_token_service
from src.utils.jwt_codec import TokenError

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(message: str) -> UnauthorizedException:
    """Build a 401 that tells the client to authenticate with a bearer token."""
    exc = UnauthorizedException(message)
    exc.headers = {"WWW-Authenticate": "Bearer"}
    return exc


async def get_authenticated_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
) -> AuthenticatedUser:
    """Return the caller identified by the bearer access token."""
    if credentials is None:
        raise _unauthorized("Missing bearer token")
    try:
        claims = token_service.decode_access_token(credentials.credentials)
        return AuthenticatedUser(
            user_id=uuid.UUID(claims["sub"]), role=UserRole(claims["roles"][0])
        )
    except (TokenError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise _unauthorized("Invalid or expired token") from exc


CurrentAuthenticatedUser = Annotated[AuthenticatedUser, Depends(get_authenticated_user)]


def require_roles(*roles: UserRole) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """Create a dependency that only admits callers with one of the given roles."""

    def dependency(authenticated_user: CurrentAuthenticatedUser) -> AuthenticatedUser:
        """Return the caller if their role is allowed or raise a 403."""
        if authenticated_user.role not in roles:
            raise ForbiddenException("You do not have access to this resource")
        return authenticated_user

    return dependency


def require_permission(
    permission: Permission,
) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """Create a dependency that only admits callers whose role grants a permission."""

    def dependency(authenticated_user: CurrentAuthenticatedUser) -> AuthenticatedUser:
        """Return the caller if they hold the permission or raise a 403."""
        if not authenticated_user.can(permission):
            raise ForbiddenException("You do not have access to this resource")
        return authenticated_user

    return dependency
