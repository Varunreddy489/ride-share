import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import CITEXT, ENUM

from src.enums import UserRole, UserStatus
from src.models.base import (
    Base,
    Mapped,
    created_datetime_column,
    mapped_column,
    updated_datetime_column,
)


class User(Base):
    """User identity, contact details, account role, and lifecycle state."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        UniqueConstraint("phone_number", name="uq_users_phone_number"),
        CheckConstraint(
            "email IS NOT NULL OR phone_number IS NOT NULL", name="ck_users_contact"
        ),
        {"schema": "identity"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str | None] = mapped_column(CITEXT())
    phone_number: Mapped[str | None] = mapped_column(Text())
    password_hash: Mapped[str | None] = mapped_column(Text())
    full_name: Mapped[str] = mapped_column(Text())
    role: Mapped[UserRole] = mapped_column(
        ENUM(UserRole, name="user_roles_enum", schema="identity", create_type=False)
    )
    status: Mapped[UserStatus] = mapped_column(
        ENUM(UserStatus, name="user_status_enum", schema="identity", create_type=False),
        server_default="ACTIVE",
    )
    created_datetime: Mapped[datetime] = created_datetime_column()
    updated_datetime: Mapped[datetime] = updated_datetime_column()
