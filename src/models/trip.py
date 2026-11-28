import uuid
from datetime import datetime

from geoalchemy2 import Geometry, WKBElement
from sqlalchemy import CheckConstraint, DateTime, Index, SmallInteger, Text, false, text
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import RideType, TripStatus
from src.models.base import (
    Base,
    Mapped,
    created_datetime_column,
    mapped_column,
    updated_datetime_column,
)


class Trip(Base):
    """A driver's solo or pooled trip, route, capacity, and current state."""

    __tablename__ = "trips"
    __table_args__ = (
        CheckConstraint("capacity BETWEEN 1 AND 8", name="ck_trips_capacity"),
        Index("ix_trips_planned_route", "planned_route", postgresql_using="gist"),
        Index(
            "ix_one_active_trip_per_driver",
            "driver_id",
            unique=True,
            postgresql_where=text(
                "status IN ('DISPATCHING', 'EN_ROUTE', 'IN_PROGRESS')"
            ),
        ),
        Index(
            "ix_trips_open_pool_route_gist",
            "planned_route",
            postgresql_using="gist",
            postgresql_where=text("mode = 'POOL_RIDE' AND accepts_insertions"),
        ),
        {"schema": "rides"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    driver_id: Mapped[uuid.UUID]
    vehicle_id: Mapped[uuid.UUID]
    city_code: Mapped[str] = mapped_column(Text())
    mode: Mapped[RideType] = mapped_column(
        ENUM(RideType, name="ride_type_enum", schema="rides", create_type=False)
    )
    status: Mapped[TripStatus] = mapped_column(
        ENUM(TripStatus, name="trip_status_enum", schema="rides", create_type=False)
    )
    capacity: Mapped[int] = mapped_column(SmallInteger())
    accepts_insertions: Mapped[bool] = mapped_column(server_default=false())
    planned_route: Mapped[WKBElement | None] = mapped_column(
        Geometry("LINESTRING", srid=4326, spatial_index=False)
    )
    version: Mapped[int] = mapped_column(server_default="0")
    started_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_datetime: Mapped[datetime] = created_datetime_column()
    updated_datetime: Mapped[datetime] = updated_datetime_column()
