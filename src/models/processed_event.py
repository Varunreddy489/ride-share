import uuid
from datetime import datetime

from sqlalchemy import Text

from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class ProcessedEvent(Base):
    """Events already processed by each consumer group, for deduplication."""

    __tablename__ = "processed_events"
    __table_args__ = {"schema": "platform"}

    consumer_group: Mapped[str] = mapped_column(Text(), primary_key=True)
    event_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    processed_datetime: Mapped[datetime] = created_datetime_column()
