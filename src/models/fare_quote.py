import uuid
from datetime import datetime
from decimal import Decimal

from geoalchemy2 import Geography, WKBElement
from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    Text,
)

from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class FareQuote(Base):
    """A rider's estimated fare and the route/pricing snapshot used."""

    __tablename__ = "fare_quotes"
    __table_args__ = (
        CheckConstraint(
            "surge_multiplier >= 1", name="ck_fare_quotes_surge_multiplier"
        ),
        Index("ix_fare_quotes_pickup", "pickup", postgresql_using="gist"),
        Index("ix_fare_quotes_dropoff", "dropoff", postgresql_using="gist"),
        Index("ix_fare_quotes_expires_datetime", "expires_datetime"),
        {"schema": "pricing"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    rider_id: Mapped[uuid.UUID]
    city_code: Mapped[str] = mapped_column(Text())
    rate_card_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pricing.rate_cards.id"))
    pickup: Mapped[WKBElement] = mapped_column(
        Geography("POINT", srid=4326, spatial_index=False)
    )
    dropoff: Mapped[WKBElement] = mapped_column(
        Geography("POINT", srid=4326, spatial_index=False)
    )
    route_distance_m: Mapped[int]
    route_duration_s: Mapped[int]
    route_polyline: Mapped[str] = mapped_column(Text())
    surge_multiplier: Mapped[Decimal] = mapped_column(Numeric(4, 2))
    solo_total_minor: Mapped[int] = mapped_column(BigInteger())
    pool_total_minor: Mapped[int | None] = mapped_column(BigInteger())
    currency: Mapped[str] = mapped_column(CHAR(3), server_default="INR")
    expires_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_datetime: Mapped[datetime] = created_datetime_column()
