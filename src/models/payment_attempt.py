import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.postgresql import ENUM

from src.enums import PaymentAttemptStatus, PaymentOperation
from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class PaymentAttempt(Base):
    """Individual authorization, capture, refund, and void attempts."""

    __tablename__ = "payment_attempts"
    __table_args__ = {"schema": "payments"}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    payment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("payments.payments.id"))
    operation: Mapped[PaymentOperation] = mapped_column(
        ENUM(
            PaymentOperation,
            name="payment_operation_enum",
            schema="payments",
            create_type=False,
        )
    )
    status: Mapped[PaymentAttemptStatus] = mapped_column(
        ENUM(
            PaymentAttemptStatus,
            name="payment_attempt_status_enum",
            schema="payments",
            create_type=False,
        )
    )
    error_code: Mapped[str | None] = mapped_column(Text())
    request_id: Mapped[str] = mapped_column(Text())
    latency_ms: Mapped[int | None]
    created_datetime: Mapped[datetime] = created_datetime_column()
