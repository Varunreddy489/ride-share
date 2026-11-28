import uuid
from datetime import datetime

from sqlalchemy import (
    CHAR,
    BigInteger,
    CheckConstraint,
    Index,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import PaymentMethod, PaymentStatus
from src.models.base import (
    Base,
    Mapped,
    created_datetime_column,
    mapped_column,
    updated_datetime_column,
)


class Payment(Base):
    """Payment state, provider references, and idempotent payment requests."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount_minor >= 0", name="ck_payments_amount"),
        UniqueConstraint("idempotency_key", name="uq_payments_idempotency_key"),
        UniqueConstraint("psp", "psp_payment_id", name="uq_payments_psp_payment"),
        Index("ix_payments_rider_history", "rider_id", text("created_datetime DESC")),
        {"schema": "payments"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    fare_id: Mapped[uuid.UUID]
    ride_id: Mapped[uuid.UUID]
    rider_id: Mapped[uuid.UUID]
    amount_minor: Mapped[int] = mapped_column(BigInteger())
    currency: Mapped[str] = mapped_column(CHAR(3))
    method: Mapped[PaymentMethod] = mapped_column(
        ENUM(
            PaymentMethod,
            name="payment_method_enum",
            schema="payments",
            create_type=False,
        )
    )
    status: Mapped[PaymentStatus] = mapped_column(
        ENUM(
            PaymentStatus,
            name="payment_status_enum",
            schema="payments",
            create_type=False,
        )
    )
    psp: Mapped[str | None] = mapped_column(Text())
    psp_payment_id: Mapped[str | None] = mapped_column(Text())
    idempotency_key: Mapped[str] = mapped_column(Text())
    version: Mapped[int] = mapped_column(server_default="0")
    created_datetime: Mapped[datetime] = created_datetime_column()
    updated_datetime: Mapped[datetime] = updated_datetime_column()
