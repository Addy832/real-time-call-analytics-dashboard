"""Test fixtures: an isolated temp-file SQLite DB and a call factory.

Env is set BEFORE importing app modules so config.settings picks up the test DB
and disables the background simulator (no rows appearing mid-assertion).
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable, Iterator
from datetime import datetime

os.environ["APP_ENABLE_SIMULATOR"] = "false"
_db_fd, _db_path = tempfile.mkstemp(suffix=".db")
os.environ["APP_DATABASE_URL"] = f"sqlite:///{_db_path}"

import pytest  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import Base, SessionLocal, create_all, engine  # noqa: E402
from app.models.call import Call, CallOutcome, CallStatus  # noqa: E402
from app.models.campaign import Campaign, Source  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db() -> Iterator[None]:
    """Give every test an empty schema so counts are exact and independent."""
    Base.metadata.drop_all(engine)
    create_all()
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def session() -> Iterator[Session]:
    with SessionLocal() as s:
        yield s


@pytest.fixture
def make_campaign(session: Session) -> Callable[..., Campaign]:
    def _make(name: str = "Test Campaign", source: Source = Source.GOOGLE_ADS) -> Campaign:
        c = Campaign(name=name, source=source, created_at=datetime(2024, 1, 1))
        session.add(c)
        session.commit()
        session.refresh(c)
        return c

    return _make


@pytest.fixture
def make_call(session: Session) -> Callable[..., Call]:
    def _make(
        campaign: Campaign,
        status: CallStatus,
        outcome: CallOutcome,
        started_at: datetime,
    ) -> Call:
        call = Call(
            campaign_id=campaign.id,
            caller_number="+1 (555) ***-0000",
            status=status,
            outcome=outcome,
            started_at=started_at,
            duration_sec=0 if status == CallStatus.MISSED else 120,
            created_at=started_at,
        )
        session.add(call)
        session.commit()
        session.refresh(call)
        return call

    return _make
