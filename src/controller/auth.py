import logging
import uuid
from datetime import UTC, datetime
from functools import cache

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from src.enums import UserStatus
from src.exceptions import AuthenticationException, ForbiddenException
from src.models.refresh_token import RefreshToken
from src.models.user import User
from src.repositories.refresh_token_repo import RefreshTokenRepository
from src.repositories.user_repo import UserRepository
from src.schemas.user import UserAuthResponse, UserLogin
from src.services.token import TokenService, get_token_service, token_hash_matches
from src.utils.jwt_codec import TokenError
from src.utils.user_utils import AuthUserUtils

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS = "Invalid email or password"
INVALID_REFRESH_TOKEN = "Invalid refresh token"


@cache
def _dummy_password_hash() -> str:
    """Return a bcrypt hash used to equalize timing for unknown users."""
    return AuthUserUtils.hash_password("dummy-password")


class AuthController:
    def __init__(
        self, session: AsyncSession, token_service: TokenService | None = None
    ):
        """Initialize authentication with repositories and a token service."""
        self.session = session
        self.auth_utils = AuthUserUtils()
        self.user_repo = UserRepository(session)
        self.token_repo = RefreshTokenRepository(session)
        self.token_service = token_service or get_token_service()

    async def login(
        self, payload: UserLogin, client_user_agent: str | None
    ) -> UserAuthResponse:
        """Verify credentials and issue an access and refresh token pair."""
        user = await self.user_repo.get_user_by_email(payload.email)

        stored_hash = user.password_hash if user else None
        password_valid = self.auth_utils.verify_password(
            stored_hash or _dummy_password_hash(), payload.password_hash
        )
        if user is None or not stored_hash or not password_valid:
            raise AuthenticationException(INVALID_CREDENTIALS)

        self._require_active(user)

        response, _ = await self._issue_tokens(
            user, uuid.uuid4(), None, client_user_agent
        )
        await self.session.commit()
        return response

    async def refresh(
        self, refresh_token: str, client_user_agent: str | None
    ) -> UserAuthResponse:
        """Rotate a refresh token and issue a new token pair."""
        now = datetime.now(UTC)
        stored, claims = await self._get_stored_token(refresh_token)

        if stored.revoked_datetime is not None:
            await self.token_repo.revoke_refresh_token_chain(stored.family_id, now)
            await self.session.commit()
            logger.warning(
                "Refresh token reuse detected: user_id=%s family_id=%s token_id=%s",
                stored.user_id,
                stored.family_id,
                stored.id,
            )
            raise AuthenticationException("Refresh token has already been used")

        if stored.expires_datetime <= now:
            raise AuthenticationException(INVALID_REFRESH_TOKEN)

        user = await self.user_repo.get_user_by_id(stored.user_id)
        if user is None:
            raise AuthenticationException(INVALID_REFRESH_TOKEN)
        self._require_active(user)

        response, new_token_id = await self._issue_tokens(
            user,
            stored.family_id,
            datetime.fromtimestamp(claims["fam_exp"], UTC),
            client_user_agent,
        )
        await self.token_repo.revoke(stored, now, new_token_id)
        await self.session.commit()
        return response

    async def logout(self, refresh_token: str) -> None:
        """Revoke the refresh-token family that a token belongs to."""
        stored, _ = await self._get_stored_token(refresh_token)
        await self.token_repo.revoke_refresh_token_chain(
            stored.family_id, datetime.now(UTC)
        )
        await self.session.commit()

    async def get_me(self, user_id: uuid.UUID) -> User:
        """Return the active user for an authenticated caller."""
        user = await self.user_repo.get_user_by_id(user_id)
        if user is None:
            raise AuthenticationException("Invalid or expired token")
        self._require_active(user)
        return user

    async def _get_stored_token(
        self, refresh_token: str
    ) -> tuple[RefreshToken, dict[str, Any]]:
        """Verify a refresh token and return its locked record and claims."""
        try:
            claims = self.token_service.decode_refresh_token(refresh_token)
            token_id = uuid.UUID(claims["jti"])
            user_id = uuid.UUID(claims["sub"])
            family_id = uuid.UUID(claims["fam"])
            int(claims["fam_exp"])
        except (TokenError, ValueError, KeyError, TypeError) as exc:
            raise AuthenticationException(INVALID_REFRESH_TOKEN) from exc

        stored = await self.token_repo.get_for_update(token_id)
        if (
            stored is None
            or stored.user_id != user_id
            or stored.family_id != family_id
            or not token_hash_matches(stored.token_hash, refresh_token)
        ):
            raise AuthenticationException(INVALID_REFRESH_TOKEN)
        return stored, claims

    @staticmethod
    def _require_active(user: User) -> None:
        """Reject accounts that are not active."""
        if user.status != UserStatus.ACTIVE:
            raise ForbiddenException("Account is not active")

    async def _issue_tokens(
        self,
        user: User,
        family_id: uuid.UUID,
        absolute_expires_datetime: datetime | None,
        client_user_agent: str | None,
    ) -> tuple[UserAuthResponse, uuid.UUID]:
        """Issue a token pair, persist the refresh token, and return its ID."""
        now = datetime.now(UTC)
        access = self.token_service.issue_access_token(user.id, user.role, now)
        refresh = self.token_service.issue_refresh_token(
            user.id, family_id, absolute_expires_datetime, now
        )
        await self.token_repo.add(
            token_id=refresh.token_id,
            user_id=user.id,
            family_id=family_id,
            token_hash=refresh.token_hash,
            expires_datetime=refresh.expires_datetime,
            client_user_agent=client_user_agent,
        )
        response = UserAuthResponse(
            access_token=access.token,
            refresh_token=refresh.token,
            expires_in=access.expires_in,
            refresh_expires_in=int((refresh.expires_datetime - now).total_seconds()),
        )
        return response, refresh.token_id
