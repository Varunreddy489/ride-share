import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    SmallInteger,
    Text,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import VehicleCategory
from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class Vehicle(Base):
    """A driver's vehicle details and active-vehicle selection."""

    __tablename__ = "vehicles"
    __table_args__ = (
        UniqueConstraint("number_plate", name="uq_vehicles_number_plate"),
        CheckConstraint("seats BETWEEN 1 AND 8", name="ck_vehicles_seats"),
        Index(
            "ix_one_active_vehicle_per_driver",
            "driver_id",
            unique=True,
            postgresql_where=text("is_active"),
        ),
        {"schema": "drivers"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    driver_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("drivers.drivers.user_id"))
    number_plate: Mapped[str] = mapped_column(Text())
    make: Mapped[str] = mapped_column(Text())
    model: Mapped[str] = mapped_column(Text())
    seats: Mapped[int] = mapped_column(SmallInteger(), server_default="4")
    category: Mapped[VehicleCategory] = mapped_column(
        ENUM(
            VehicleCategory,
            name="vehicle_category_enum",
            schema="drivers",
            create_type=False,
        )
    )
    is_active: Mapped[bool] = mapped_column(server_default=false())
    created_datetime: Mapped[datetime] = created_datetime_column()
