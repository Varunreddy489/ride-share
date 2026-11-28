import uuid
from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import MatchResponse
from src.models.base import Base, Mapped, mapped_column


class RideMatchParticipant(Base):
    """A ride's response and pricing impact within a matching proposal."""

    __tablename__ = "ride_match_participants"
    __table_args__ = (
        CheckConstraint(
            "savings_minor >= 0", name="ck_ride_match_participants_savings"
        ),
        CheckConstraint(
            "added_duration_s >= 0", name="ck_ride_match_participants_duration"
        ),
        {"schema": "matching"},
    )

    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("matching.ride_matches.id", ondelete="CASCADE"), primary_key=True
    )
    ride_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    response: Mapped[MatchResponse] = mapped_column(
        ENUM(
            MatchResponse,
            name="match_response_enum",
            schema="matching",
            create_type=False,
        ),
        server_default="PENDING",
    )
    savings_minor: Mapped[int] = mapped_column(BigInteger())
    added_duration_s: Mapped[int]
    responded_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
