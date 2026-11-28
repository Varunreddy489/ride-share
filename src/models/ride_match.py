import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import DateTime, Index, Numeric, text
from sqlalchemy.dialects.postgresql import ENUM, JSONB

from src.enums import MatchAlgorithm, MatchStatus
from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class RideMatch(Base):
    """A ride-matching proposal with its plan and resolution deadline."""

    __tablename__ = "ride_matches"
    __table_args__ = (
        Index(
            "ix_pending_matches_expiry",
            "expires_datetime",
            postgresql_where=text("status = 'PENDING'"),
        ),
        {"schema": "matching"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    trip_id: Mapped[uuid.UUID | None]
    status: Mapped[MatchStatus] = mapped_column(
        ENUM(
            MatchStatus, name="match_status_enum", schema="matching", create_type=False
        )
    )
    plan: Mapped[dict[str, Any]] = mapped_column(JSONB())
    algorithm: Mapped[MatchAlgorithm] = mapped_column(
        ENUM(
            MatchAlgorithm,
            name="match_algorithm_enum",
            schema="matching",
            create_type=False,
            values_callable=lambda members: [item.value for item in members],
        )
    )
    ride_match_score: Mapped[Decimal] = mapped_column(Numeric())
    expires_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_datetime: Mapped[datetime] = created_datetime_column()
