import uuid

from sqlalchemy import (
    BigInteger,
    ForeignKey,
    SmallInteger,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import FareItemType
from src.models.base import Base, Mapped, mapped_column


class FareBreakdown(Base):
    """Ordered, auditable charge and adjustment line items for a fare."""

    __tablename__ = "fare_breakdowns"
    __table_args__ = (
        UniqueConstraint("fare_id", "seq", name="uq_fare_breakdowns_fare_seq"),
        {"schema": "pricing"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    fare_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pricing.fares.id"))
    item_type: Mapped[FareItemType] = mapped_column(
        ENUM(
            FareItemType,
            name="fare_item_type_enum",
            schema="pricing",
            create_type=False,
        )
    )
    amount_minor: Mapped[int] = mapped_column(BigInteger())
    description: Mapped[str | None] = mapped_column(Text())
    seq: Mapped[int] = mapped_column(SmallInteger())
