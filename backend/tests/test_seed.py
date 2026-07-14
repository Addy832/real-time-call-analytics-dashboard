"""Integration test for the seeder (CLAUDE.md §9).

Runs the real `seed()` against the isolated test DB (conftest points
APP_DATABASE_URL at a temp file) and asserts the invariants a reviewer would
care about: campaigns created, only terminal calls, nothing in the future, and
reproducibility from the fixed RNG seed.
"""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.data.distributions import CAMPAIGN_SPECS
from app.data.seed import seed
from app.models.call import Call, CallOutcome, CallStatus
from app.models.campaign import Campaign


def test_seed_creates_all_campaigns_and_some_calls(session: Session):
    n = seed()
    assert n > 0

    campaign_count = session.scalar(select(func.count()).select_from(Campaign))
    assert campaign_count == len(CAMPAIGN_SPECS)

    call_count = session.scalar(select(func.count()).select_from(Call))
    assert call_count == n


def test_seed_only_produces_terminal_fully_processed_calls(session: Session):
    seed()
    calls = list(session.scalars(select(Call)).all())
    for c in calls:
        assert c.status in (CallStatus.CONNECTED, CallStatus.MISSED)
        assert c.outcome in (CallOutcome.CONVERTED, CallOutcome.NOT_CONVERTED)
        # A MISSED call is always NOT_CONVERTED and has zero duration (CLAUDE.md §4.1).
        if c.status is CallStatus.MISSED:
            assert c.outcome is CallOutcome.NOT_CONVERTED
            assert c.duration_sec == 0


def test_seed_does_not_generate_future_calls(session: Session):
    seed()
    latest = session.scalar(select(func.max(Call.started_at)))
    assert latest is not None
    assert latest < utcnow()


def test_seed_is_reproducible(session: Session):
    # Fixed RNG seed → identical row count on a rebuild (idempotent + reproducible).
    first = seed()
    second = seed()
    assert first == second
    # And the wipe-and-rebuild left exactly one generation's worth of rows.
    assert session.scalar(select(func.count()).select_from(Call)) == second
