import uuid
from datetime import datetime

from geoalchemy2 import Geography, WKBElement
from sqlalchemy import REAL, CheckConstraint, DateTime, Index, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import LocationAvailability
from src.models.base import Base, Mapped, mapped_column


class DriverLocation(Base):
    """Each driver's latest location for dispatch and operational queries."""

    __tablename__ = "driver_locations"
    __table_args__ = (
        CheckConstraint(
            "heading_deg IS NULL OR heading_deg BETWEEN 0 AND 359",
            name="ck_driver_locations_heading",
        ),
        Index("ix_driver_locations_location", "location", postgresql_using="gist"),
        {"schema": "tracking", "postgresql_with": {"fillfactor": "70"}},
    )

    driver_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    city_code: Mapped[str] = mapped_column(Text())
    location: Mapped[WKBElement] = mapped_column(
        Geography("POINT", srid=4326, spatial_index=False)
    )
    heading_deg: Mapped[int | None] = mapped_column(SmallInteger())
    speed_mps: Mapped[float | None] = mapped_column(REAL())
    accuracy_m: Mapped[float | None] = mapped_column(REAL())
    availability: Mapped[LocationAvailability] = mapped_column(
        ENUM(
            LocationAvailability,
            name="location_availability_enum",
            schema="tracking",
            create_type=False,
        )
    )
    recorded_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_datetime: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
