import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.refresh_token import RefreshToken


class RefreshTokenRepository:
    """Persists refresh-token hashes and their rotation state."""

    def __init__(self, session: AsyncSession):
        """Initialize the repository with a database session."""
        self.session = session

    async def add(
        self,
        *,
        token_id: uuid.UUID,
        user_id: uuid.UUID,
        family_id: uuid.UUID,
        token_hash: bytes,
        expires_datetime: datetime,
        client_user_agent: str | None,
    ) -> RefreshToken:
        """Insert a refresh-token record."""
        token = RefreshToken(
            id=token_id,
            user_id=user_id,
            family_id=family_id,
            token_hash=token_hash,
            expires_datetime=expires_datetime,
            user_agent=client_user_agent,
        )
        self.session.add(token)
        await self.session.flush()
        return token

    async def get_for_update(self, token_id: uuid.UUID) -> RefreshToken | None:
        """Fetch a refresh-token record and lock its row until the transaction ends."""
        result = await self.session.execute(
            select(RefreshToken).where(RefreshToken.id == token_id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def revoke(
        self, token: RefreshToken, revoked_datetime: datetime, replaced_by: uuid.UUID
    ) -> None:
        """Revoke a token and record the token that replaced it."""
        token.revoked_datetime = revoked_datetime
        token.replaced_by = replaced_by
        await self.session.flush()

    async def revoke_refresh_token_chain(
        self, family_id: uuid.UUID, revoked_datetime: datetime
    ) -> None:
        """Revoke every active refresh token in the same login session."""
        await self.session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_datetime.is_(None),
            )
            .values(revoked_datetime=revoked_datetime)
        )
