import uuid

from geoalchemy2 import Geometry, WKBElement
from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    SmallInteger,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY

from src.models.base import Base, Mapped, mapped_column


class TripSegment(Base):
    """A realized trip leg, its measurements, path, and onboard riders."""

    __tablename__ = "trip_segments"
    __table_args__ = (
        CheckConstraint("distance_m >= 0", name="ck_trip_segments_distance"),
        CheckConstraint("duration_s >= 0", name="ck_trip_segments_duration"),
        UniqueConstraint("trip_id", "seq", name="uq_trip_segments_trip_seq"),
        Index("ix_trip_segments_path", "path", postgresql_using="gist"),
        Index(
            "ix_trip_segments_onboard_ride_ids",
            "onboard_ride_ids",
            postgresql_using="gin",
        ),
        {"schema": "rides"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    trip_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rides.trips.id"))
    seq: Mapped[int] = mapped_column(SmallInteger())
    from_stop_id: Mapped[uuid.UUID | None]
    to_stop_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rides.trip_stops.id"))
    distance_m: Mapped[int]
    duration_s: Mapped[int]
    onboard_ride_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(Uuid()))
    path: Mapped[WKBElement | None] = mapped_column(
        Geometry("LINESTRING", srid=4326, spatial_index=False)
    )
