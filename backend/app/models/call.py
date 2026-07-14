"""Call ORM model plus the two independent status dimensions.

The single most important modeling decision (CLAUDE.md §4.1): we split
"was the call answered?" (`status`) from "did it produce a business result?"
(`outcome`). Collapsing them into one enum would block later features like
callback tracking and delayed/attributed conversions.
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class CallStatus(enum.StrEnum):
    """Answered-state dimension."""

    CONNECTED = "CONNECTED"
    MISSED = "MISSED"


class CallOutcome(enum.StrEnum):
    """Business-outcome dimension. A MISSED call is always NOT_CONVERTED."""

    CONVERTED = "CONVERTED"
    NOT_CONVERTED = "NOT_CONVERTED"


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"), nullable=False)
    caller_number: Mapped[str] = mapped_column(String(32), nullable=False)
    # create_constraint=True emits a DB CHECK (status IN (...)) so the enum is
    # enforced at the SQL layer, not just by the Python type.
    status: Mapped[CallStatus] = mapped_column(
        SAEnum(CallStatus, name="call_status", create_constraint=True), nullable=False
    )
    outcome: Mapped[CallOutcome] = mapped_column(
        SAEnum(CallOutcome, name="call_outcome", create_constraint=True), nullable=False
    )

    # started_at drives time buckets (when the call happened); created_at drives
    # "recent" ordering (when the row was written). They differ for seeded history.
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    duration_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    campaign: Mapped[Campaign] = relationship(back_populates="calls")  # noqa: F821

    # Constraints below are the DB's last line of defense for the domain
    # invariants that services/conversion.py enforces in application code. The
    # duplication is deliberate: app logic gives good UX/errors, the DB guarantees
    # no bad row can exist regardless of how it was written (CLAUDE.md §4.1, §5).
    # Enum members serialise to their string value (StrEnum: name == value).
    __table_args__ = (
        Index("ix_calls_started_at", "started_at"),
        Index("ix_calls_campaign_id", "campaign_id"),
        # A missed call can never be a conversion (§4.1).
        CheckConstraint(
            "NOT (status = 'MISSED' AND outcome = 'CONVERTED')",
            name="ck_calls_missed_not_converted",
        ),
        # Duration is never negative, and a missed call has no talk time (§5).
        CheckConstraint("duration_sec >= 0", name="ck_calls_duration_nonneg"),
        CheckConstraint(
            "status = 'CONNECTED' OR duration_sec = 0",
            name="ck_calls_missed_zero_duration",
        ),
        # A row can't be written before the call it records happened.
        CheckConstraint("created_at >= started_at", name="ck_calls_created_after_started"),
    )
