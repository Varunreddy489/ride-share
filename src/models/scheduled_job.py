import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, text
from sqlalchemy.dialects.postgresql import ENUM, JSONB

from src.enums import JobStatus, JobType
from src.models.base import Base, Mapped, mapped_column


class ScheduledJob(Base):
    """Delayed jobs such as offer and proposal expiration work."""

    __tablename__ = "scheduled_jobs"
    __table_args__ = (
        Index(
            "ix_scheduled_jobs_pending_run_datetime",
            "run_datetime",
            postgresql_where=text("status = 'PENDING'"),
        ),
        {"schema": "platform"},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    job_type: Mapped[JobType] = mapped_column(
        ENUM(JobType, name="job_type_enum", schema="platform", create_type=False)
    )
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB())
    run_datetime: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[JobStatus] = mapped_column(
        ENUM(JobStatus, name="job_status_enum", schema="platform", create_type=False),
        server_default="PENDING",
    )
    attempts: Mapped[int] = mapped_column(server_default="0")
