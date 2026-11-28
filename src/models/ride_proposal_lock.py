import uuid

from sqlalchemy import ForeignKey

from src.models.base import Base, Mapped, mapped_column


class RideProposalLock(Base):
    """Prevents a ride from being in multiple pending proposals at once."""

    __tablename__ = "ride_proposal_lock"
    __table_args__ = {"schema": "matching"}

    ride_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("matching.ride_matches.id", ondelete="CASCADE")
    )
