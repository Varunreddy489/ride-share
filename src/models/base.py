from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, MappedColumn, mapped_column


class Base(DeclarativeBase):
    pass


def created_datetime_column() -> MappedColumn[datetime]:
    """Create a timestamp column defaulting to the current database time."""
    return mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


def updated_datetime_column() -> MappedColumn[datetime]:
    """Create a timestamp column updated on changes."""
    return mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


__all__ = [
    "Base",
    "Mapped",
    "created_datetime_column",
    "mapped_column",
    "updated_datetime_column",
]
