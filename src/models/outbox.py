import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    DateTime,
    Identity,
    Index,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ENUM, JSONB

from src.enums import EventType
from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class Outbox(Base):
    """Events persisted transactionally until published to the event bus."""

    __tablename__ = "outbox"
    __table_args__ = (
        UniqueConstraint("event_id", name="uq_outbox_event_id"),
        Index(
            "ix_outbox_unpublished",
            "id",
            postgresql_where=text("published_datetime IS NULL"),
        ),
        {"schema": "platform"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger(), Identity(always=True), primary_key=True
    )
    event_id: Mapped[uuid.UUID]
    topic: Mapped[str] = mapped_column(Text())
    partition_key: Mapped[str] = mapped_column(Text())
    event_type: Mapped[EventType] = mapped_column(
        ENUM(
            EventType,
            name="event_type_enum",
            schema="platform",
            create_type=False,
            values_callable=lambda members: [item.value for item in members],
        )
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB())
    headers: Mapped[dict[str, Any]] = mapped_column(
        JSONB(), server_default=text("'{}'::jsonb")
    )
    created_datetime: Mapped[datetime] = created_datetime_column()
    published_datetime: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
