import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM, ExcludeConstraint

from src.enums import RideType, VehicleCategory
from src.models.base import Base, Mapped, mapped_column


class RateCard(Base):
    """Versioned city/product pricing; effective periods cannot overlap."""

    __tablename__ = "rate_cards"
    __table_args__ = (
        CheckConstraint(
            "pool_discount_bps BETWEEN 0 AND 9000", name="ck_rate_cards_pool_discount"
        ),
        UniqueConstraint(
            "city_code",
            "product",
            "vehicle_category",
            "version",
            name="uq_rate_cards_version",
        ),
        ExcludeConstraint(
            ("city_code", "="),
            ("product", "="),
            ("vehicle_category", "="),
            (
                text("tstzrange(effective_from_datetime, effective_to_datetime)"),
                "&&",
            ),
            using="gist",
            name="no_overlap",
        ),
        {"schema": "pricing"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    city_code: Mapped[str] = mapped_column(Text())
    product: Mapped[RideType] = mapped_column(
        ENUM(RideType, name="ride_type_enum", schema="rides", create_type=False)
    )
    vehicle_category: Mapped[VehicleCategory] = mapped_column(
        ENUM(
            VehicleCategory,
            name="vehicle_category_enum",
            schema="drivers",
            create_type=False,
        )
    )
    version: Mapped[int]
    base_minor: Mapped[int] = mapped_column(BigInteger())
    per_km_minor: Mapped[int] = mapped_column(BigInteger())
    per_min_minor: Mapped[int] = mapped_column(BigInteger())
    minimum_minor: Mapped[int] = mapped_column(BigInteger())
    booking_fee_minor: Mapped[int] = mapped_column(BigInteger())
    pool_discount_bps: Mapped[int] = mapped_column(Integer(), server_default="0")
    tax_bps: Mapped[int] = mapped_column(Integer(), server_default="500")
    effective_from_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    effective_to_datetime: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
