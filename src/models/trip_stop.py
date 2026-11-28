import uuid
from datetime import datetime

from geoalchemy2 import Geography, WKBElement
from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import StopStatus, StopType
from src.models.base import Base, Mapped, mapped_column


class TripStop(Base):
    """An ordered pickup or dropoff stop planned for a trip."""

    __tablename__ = "trip_stops"
    __table_args__ = (
        UniqueConstraint("ride_id", "stop_type", name="uq_trip_stops_ride_stop_type"),
        UniqueConstraint(
            "trip_id",
            "stop_sequence",
            name="uq_trip_stops_trip_stop_sequence",
            deferrable=True,
            initially="DEFERRED",
        ),
        Index("ix_trip_stops_location", "location", postgresql_using="gist"),
        {"schema": "rides"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    trip_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rides.trips.id", ondelete="CASCADE")
    )
    ride_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rides.rides.id"))
    stop_type: Mapped[StopType] = mapped_column(
        ENUM(StopType, name="stop_kind_enum", schema="rides", create_type=False)
    )
    stop_sequence: Mapped[int] = mapped_column(SmallInteger())
    status: Mapped[StopStatus] = mapped_column(
        ENUM(StopStatus, name="stop_status_enum", schema="rides", create_type=False),
        server_default="PLANNED",
    )
    location: Mapped[WKBElement] = mapped_column(
        Geography("POINT", srid=4326, spatial_index=False)
    )
    planned_eta_datetime: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    arrived_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
