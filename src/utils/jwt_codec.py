import logging
from functools import lru_cache
from typing import Any, Literal

import jwt

from src.config import Settings, get_settings

logger = logging.getLogger(__name__)

TokenType = Literal["access", "refresh"]

REQUIRED_CLAIMS = ["exp", "iat", "sub", "aud", "iss", "jti", "typ"]


class TokenError(Exception):
    """Raised when a token is malformed, expired, or fails verification."""


def _normalize_pem(value: str) -> str:
    """Convert escaped newlines in a single-line PEM value to real newlines."""
    return value.strip().replace("\\n", "\n")


class JWTSignerVerifier:
    """Signs and verifies JWTs with a pinned algorithm, issuer, and audience."""

    ALGORITHM = "ES256"

    def __init__(
        self,
        *,
        private_key: str,
        public_key: str,
        key_id: str,
        issuer: str,
        audience: str,
        leeway_seconds: int,
    ) -> None:
        """Store the signing keys and the claims every token must satisfy."""
        self._private_key = private_key
        self._public_key = public_key
        self._key_id = key_id
        self._issuer = issuer
        self._audience = audience
        self._leeway_seconds = leeway_seconds

    @classmethod
    def from_settings(cls, settings: Settings) -> "JWTSignerVerifier":
        """Build a signer and verifier from application settings, requiring both keys."""
        private_key = (
            settings.jwt_private_key.get_secret_value()
            if settings.jwt_private_key
            else ""
        )
        public_key = (
            settings.jwt_public_key.get_secret_value()
            if settings.jwt_public_key
            else ""
        )
        if not private_key.strip() or not public_key.strip():
            logger.error(
                "JWT_PRIVATE_KEY and JWT_PUBLIC_KEY must be set; "
                "generate them with scripts/gen_jwt_keys.py"
            )
            raise RuntimeError("JWT signing keys are not configured")
        return cls(
            private_key=_normalize_pem(private_key),
            public_key=_normalize_pem(public_key),
            key_id=settings.jwt_key_id,
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            leeway_seconds=settings.jwt_leeway_seconds,
        )

    def encode(self, claims: dict[str, Any]) -> str:
        """Sign claims and include the key ID in the token header."""
        payload = {**claims, "iss": self._issuer, "aud": self._audience}
        return jwt.encode(
            payload,
            self._private_key,
            algorithm=self.ALGORITHM,
            headers={"kid": self._key_id},
        )

    def decode(self, token: str, token_type: TokenType) -> dict[str, Any]:
        """Verify a token's signature and claims and require the expected type."""
        try:
            claims = jwt.decode(
                token,
                self._public_key,
                algorithms=[self.ALGORITHM],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": REQUIRED_CLAIMS},
                leeway=self._leeway_seconds,
            )
        except jwt.PyJWTError as exc:
            raise TokenError(type(exc).__name__) from exc
        if claims["typ"] != token_type:
            raise TokenError("WrongTokenType")
        return claims


@lru_cache
def get_jwt_signer_verifier() -> JWTSignerVerifier:
    """Return the cached signer and verifier built from application settings."""
    return JWTSignerVerifier.from_settings(get_settings())
