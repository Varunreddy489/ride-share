import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import LargeBinary, Text
from sqlalchemy.dialects.postgresql import ENUM, JSONB

from src.enums import IdempotencyStatus
from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class IdempotencyKey(Base):
    """HTTP idempotency keys and their cached response for each user."""

    __tablename__ = "idempotency_keys"
    __table_args__ = {"schema": "platform"}

    key: Mapped[str] = mapped_column(Text(), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    request_hash: Mapped[bytes] = mapped_column(LargeBinary())
    status: Mapped[IdempotencyStatus] = mapped_column(
        ENUM(
            IdempotencyStatus,
            name="idempotency_status_enum",
            schema="platform",
            create_type=False,
        )
    )
    response_code: Mapped[int | None]
    response_body: Mapped[dict[str, Any] | None] = mapped_column(JSONB())
    created_datetime: Mapped[datetime] = created_datetime_column()
