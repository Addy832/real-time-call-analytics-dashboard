"""Call response schemas.

The wire model carries the raw two-dimension state (status, outcome) *and* the
derived display_status so the frontend never re-derives domain logic — the
mapping lives once on the backend (CLAUDE.md §4.1).
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, computed_field

from app.models.call import Call, CallOutcome, CallStatus
from app.services.conversion import DisplayStatus, derive_display_status


class CallOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    campaign_id: int
    caller_number: str = Field(min_length=1, max_length=32)
    status: CallStatus
    outcome: CallOutcome
    started_at: datetime
    duration_sec: int = Field(ge=0)  # never negative; 0 for missed calls
    created_at: datetime

    # Denormalised for display convenience — the feed labels calls by campaign.
    campaign_name: str | None = None
    source: str | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def display_status(self) -> DisplayStatus:
        return derive_display_status(self.status, self.outcome)

    @classmethod
    def from_orm_call(cls, call: Call) -> CallOut:
        """Build from an ORM Call, flattening campaign fields for the feed."""
        return cls(
            id=call.id,
            campaign_id=call.campaign_id,
            caller_number=call.caller_number,
            status=call.status,
            outcome=call.outcome,
            started_at=call.started_at,
            duration_sec=call.duration_sec,
            created_at=call.created_at,
            campaign_name=call.campaign.name if call.campaign else None,
            source=call.campaign.source.value if call.campaign else None,
        )


class CallPage(BaseModel):
    """Cursor-paginated page of calls, newest first."""

    items: list[CallOut]
    next_cursor: int | None = None
