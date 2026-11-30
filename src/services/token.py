import hashlib
import hmac
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from src.config import Settings, get_settings
from src.enums import UserRole
from src.schemas.auth import IssuedAccessToken, IssuedRefreshToken
from src.utils.jwt_codec import JWTSignerVerifier, get_jwt_signer_verifier


def hash_token(token: str) -> bytes:
    """Return the SHA-256 digest stored in place of a refresh token."""
    return hashlib.sha256(token.encode("utf-8")).digest()


def token_hash_matches(stored_hash: bytes, token: str) -> bool:
    """Compare a stored digest with a presented token in constant time."""
    return hmac.compare_digest(stored_hash, hash_token(token))


class TokenService:
    """Builds claims and issues access and refresh tokens."""

    def __init__(
        self, jwt_signer_verifier: JWTSignerVerifier, settings: Settings
    ) -> None:
        """Store the JWT signer and verifier and token lifetimes."""
        self._jwt_signer_verifier = jwt_signer_verifier
        self._access_ttl = timedelta(minutes=settings.access_token_expire_minutes)
        self._refresh_ttl = timedelta(days=settings.refresh_token_expire_days)
        self._absolute_ttl = timedelta(days=settings.refresh_token_absolute_days)

    @property
    def access_expires_in(self) -> int:
        """Return the access token lifetime in seconds."""
        return int(self._access_ttl.total_seconds())

    def decode_access_token(self, token: str) -> dict[str, Any]:
        """Verify an access token and return its claims."""
        return self._jwt_signer_verifier.decode(token, "access")

    def decode_refresh_token(self, token: str) -> dict[str, Any]:
        """Verify a refresh token and return its claims."""
        return self._jwt_signer_verifier.decode(token, "refresh")

    def issue_access_token(
        self, user_id: uuid.UUID, role: UserRole, now: datetime | None = None
    ) -> IssuedAccessToken:
        """Sign a short-lived access token for a user."""
        issued_at = now or datetime.now(UTC)
        claims = {
            "sub": str(user_id),
            "roles": [str(role)],
            "typ": "access",
            "jti": str(uuid.uuid4()),
            "iat": int(issued_at.timestamp()),
            "exp": int((issued_at + self._access_ttl).timestamp()),
        }
        return IssuedAccessToken(
            self._jwt_signer_verifier.encode(claims), self.access_expires_in
        )

    def issue_refresh_token(
        self,
        user_id: uuid.UUID,
        family_id: uuid.UUID,
        absolute_expires_datetime: datetime | None = None,
        now: datetime | None = None,
    ) -> IssuedRefreshToken:
        """Sign a refresh token whose expiry never passes its family's absolute limit."""
        issued_at = now or datetime.now(UTC)
        absolute = absolute_expires_datetime or issued_at + self._absolute_ttl
        expires = min(issued_at + self._refresh_ttl, absolute)
        token_id = uuid.uuid4()
        claims = {
            "sub": str(user_id),
            "typ": "refresh",
            "jti": str(token_id),
            "fam": str(family_id),
            "fam_exp": int(absolute.timestamp()),
            "iat": int(issued_at.timestamp()),
            "exp": int(expires.timestamp()),
        }
        token = self._jwt_signer_verifier.encode(claims)
        return IssuedRefreshToken(
            token=token,
            token_id=token_id,
            token_hash=hash_token(token),
            expires_datetime=expires,
            absolute_expires_datetime=absolute,
        )


def get_token_service() -> TokenService:
    """Return a token service using the configured JWT signer and settings."""
    return TokenService(get_jwt_signer_verifier(), get_settings())
