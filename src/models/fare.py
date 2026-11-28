import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CHAR, BigInteger, CheckConstraint, UniqueConstraint
from sqlalchemy.dialects.postgresql import ENUM, JSONB

from src.enums import FareAlgorithm, FareStatus
from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class Fare(Base):
    """Finalized fare totals and calculation inputs for a ride."""

    __tablename__ = "fares"
    __table_args__ = (
        UniqueConstraint("ride_id", name="uq_fares_ride_id"),
        CheckConstraint("total_minor >= 0", name="ck_fares_total"),
        {"schema": "pricing"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    ride_id: Mapped[uuid.UUID]
    trip_id: Mapped[uuid.UUID]
    quote_id: Mapped[uuid.UUID]
    algorithm: Mapped[FareAlgorithm] = mapped_column(
        ENUM(
            FareAlgorithm,
            name="fare_algorithm_enum",
            schema="pricing",
            create_type=False,
            values_callable=lambda members: [item.value for item in members],
        )
    )
    algorithm_inputs: Mapped[dict[str, Any]] = mapped_column(JSONB())
    subtotal_minor: Mapped[int] = mapped_column(BigInteger())
    tax_minor: Mapped[int] = mapped_column(BigInteger())
    total_minor: Mapped[int] = mapped_column(BigInteger())
    currency: Mapped[str] = mapped_column(CHAR(3))
    status: Mapped[FareStatus] = mapped_column(
        ENUM(FareStatus, name="fare_status_enum", schema="pricing", create_type=False)
    )
    created_datetime: Mapped[datetime] = created_datetime_column()
