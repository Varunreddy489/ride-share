import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, text
from sqlalchemy.dialects.postgresql import JSONB

from src.models.base import Base, Mapped, mapped_column


class Rider(Base):
    """Rider-specific ratings and preferences for an identity."""

    __tablename__ = "riders"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_riders_rating"),
        {"schema": "identity"},
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("identity.users.id", ondelete="CASCADE"), primary_key=True
    )
    rating: Mapped[Decimal] = mapped_column(Numeric(3, 2), server_default="5.00")
    rating_count: Mapped[int] = mapped_column(server_default="0")
    preferences: Mapped[dict[str, Any]] = mapped_column(
        JSONB(), server_default=text("'{}'::jsonb")
    )
