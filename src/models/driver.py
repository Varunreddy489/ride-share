import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Index, Numeric, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import DriverApprovalStatus, DriverAvailability
from src.models.base import (
    Base,
    Mapped,
    created_datetime_column,
    mapped_column,
    updated_datetime_column,
)


class Driver(Base):
    """Driver onboarding, approval, availability, and rating information."""

    __tablename__ = "drivers"
    __table_args__ = (
        UniqueConstraint("license_number", name="uq_drivers_license_number"),
        CheckConstraint(
            "availability = 'INACTIVE' OR status = 'APPROVED'",
            name="ck_drivers_approved_availability",
        ),
        Index("ix_drivers_city_availability", "city_code", "availability"),
        {"schema": "drivers"},
    )

    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    city_code: Mapped[str] = mapped_column(Text())
    license_number: Mapped[str] = mapped_column(Text())
    status: Mapped[DriverApprovalStatus] = mapped_column(
        ENUM(
            DriverApprovalStatus,
            name="driver_approval_status_enum",
            schema="drivers",
            create_type=False,
        ),
        server_default="PENDING_APPROVAL",
    )
    availability: Mapped[DriverAvailability] = mapped_column(
        ENUM(
            DriverAvailability,
            name="driver_status_enum",
            schema="drivers",
            create_type=False,
        )
    )
    rating: Mapped[Decimal] = mapped_column(Numeric(3, 2), server_default="5.00")
    created_datetime: Mapped[datetime] = created_datetime_column()
    updated_datetime: Mapped[datetime] = updated_datetime_column()
