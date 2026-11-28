import uuid
from datetime import datetime

from geoalchemy2 import Geography, WKBElement
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import CancellationActor, RideStatus, RideType
from src.models.base import (
    Base,
    Mapped,
    mapped_column,
    updated_datetime_column,
)


class Ride(Base):
    """A rider's requested journey, locations, and matching lifecycle."""

    __tablename__ = "rides"
    __table_args__ = (
        CheckConstraint("seats BETWEEN 1 AND 2", name="ck_rides_seats"),
        CheckConstraint(
            "NOT ST_Equals(pickup::geometry, dropoff::geometry)",
            name="ck_rides_distinct_endpoints",
        ),
        Index("ix_rides_pickup", "pickup", postgresql_using="gist"),
        Index("ix_rides_dropoff", "dropoff", postgresql_using="gist"),
        Index(
            "ix_one_active_ride_per_rider",
            "rider_id",
            unique=True,
            postgresql_where=text(
                "status NOT IN ('COMPLETED', 'CANCELLED', 'NO_SHOW', 'NO_DRIVERS')"
            ),
        ),
        Index("ix_rides_rider_history", "rider_id", text("requested_datetime DESC")),
        Index("ix_rides_trip", "trip_id"),
        Index(
            "ix_rides_matching_pickup_gist",
            "pickup",
            postgresql_using="gist",
            postgresql_where=text("status = 'MATCHING'"),
        ),
        {"schema": "rides"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    rider_id: Mapped[uuid.UUID]
    trip_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("rides.trips.id"))
    quote_id: Mapped[uuid.UUID]
    city_code: Mapped[str] = mapped_column(Text())
    product: Mapped[RideType] = mapped_column(
        ENUM(RideType, name="ride_type_enum", schema="rides", create_type=False)
    )
    seats: Mapped[int] = mapped_column(SmallInteger(), server_default="1")
    status: Mapped[RideStatus] = mapped_column(
        ENUM(RideStatus, name="ride_status_enum", schema="rides", create_type=False)
    )
    pickup: Mapped[WKBElement] = mapped_column(
        Geography("POINT", srid=4326, spatial_index=False)
    )
    dropoff: Mapped[WKBElement] = mapped_column(
        Geography("POINT", srid=4326, spatial_index=False)
    )
    pickup_h3_r9: Mapped[str] = mapped_column(Text())
    solo_distance_m: Mapped[int]
    solo_duration_s: Mapped[int]
    max_pickup_datetime: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    max_dropoff_datetime: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    cancelled_by: Mapped[CancellationActor | None] = mapped_column(
        ENUM(
            CancellationActor,
            name="cancellation_actor_enum",
            schema="rides",
            create_type=False,
        )
    )
    cancel_reason: Mapped[str | None] = mapped_column(Text())
    requested_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    picked_up_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dropped_off_datetime: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    version: Mapped[int] = mapped_column(server_default="0")
    updated_datetime: Mapped[datetime] = updated_datetime_column()
