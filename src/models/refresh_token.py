import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, LargeBinary, Text, text

from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class RefreshToken(Base):
    """Refresh-token hashes and rotation/revocation metadata."""

    __tablename__ = "refresh_tokens"
    __table_args__ = (
        Index(
            "ix_refresh_tokens_active_user",
            "user_id",
            postgresql_where=text("revoked_datetime IS NULL"),
        ),
        Index("ix_refresh_tokens_family", "family_id"),
        {"schema": "identity"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("identity.users.id", ondelete="CASCADE")
    )
    family_id: Mapped[uuid.UUID]
    token_hash: Mapped[bytes] = mapped_column(LargeBinary())
    expires_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    replaced_by: Mapped[uuid.UUID | None]
    user_agent: Mapped[str | None] = mapped_column(Text())
    created_datetime: Mapped[datetime] = created_datetime_column()
