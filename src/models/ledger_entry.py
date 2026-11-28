import uuid
from datetime import datetime

from sqlalchemy import CHAR, BigInteger, Identity, Index, Text

from src.models.base import Base, Mapped, created_datetime_column, mapped_column


class LedgerEntry(Base):
    """Append-only double-entry record of money movements."""

    __tablename__ = "ledger_entries"
    __table_args__ = (
        Index("ix_ledger_entries_account_created", "account", "created_datetime"),
        {"schema": "payments"},
    )

    id: Mapped[int] = mapped_column(
        BigInteger(), Identity(always=True), primary_key=True
    )
    transaction_id: Mapped[uuid.UUID]
    account: Mapped[str] = mapped_column(Text())
    amount_minor: Mapped[int] = mapped_column(BigInteger())
    currency: Mapped[str] = mapped_column(CHAR(3))
    ride_id: Mapped[uuid.UUID | None]
    created_datetime: Mapped[datetime] = created_datetime_column()
