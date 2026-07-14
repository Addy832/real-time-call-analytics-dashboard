"""DB-level integrity tests: the CHECK constraints and FK enforcement added to
guarantee the domain invariants regardless of how a row is written.

These bypass the service layer on purpose — they insert straight through the ORM
(and, for the enum CHECK, raw SQL) to prove the *database* rejects bad rows, not
just the Python code.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.call import Call, CallOutcome, CallStatus

_T0 = datetime(2026, 1, 1, 12, 0, 0)


def _call(campaign_id: int, **overrides) -> Call:
    base = dict(
        campaign_id=campaign_id,
        caller_number="+1 (555) ***-0000",
        status=CallStatus.CONNECTED,
        outcome=CallOutcome.NOT_CONVERTED,
        started_at=_T0,
        duration_sec=60,
        created_at=_T0,
    )
    base.update(overrides)
    return Call(**base)


def test_valid_row_inserts(session: Session, make_campaign):
    c = make_campaign()
    session.add(_call(c.id))
    session.commit()  # sanity: a well-formed row is accepted


def test_missed_call_cannot_be_converted(session: Session, make_campaign):
    # The core §4.1 invariant, enforced by the DB now — not just conversion.py.
    c = make_campaign()
    session.add(
        _call(c.id, status=CallStatus.MISSED, outcome=CallOutcome.CONVERTED, duration_sec=0)
    )
    with pytest.raises(IntegrityError):
        session.commit()


def test_negative_duration_rejected(session: Session, make_campaign):
    c = make_campaign()
    session.add(_call(c.id, duration_sec=-1))
    with pytest.raises(IntegrityError):
        session.commit()


def test_missed_call_must_have_zero_duration(session: Session, make_campaign):
    c = make_campaign()
    session.add(
        _call(c.id, status=CallStatus.MISSED, outcome=CallOutcome.NOT_CONVERTED, duration_sec=42)
    )
    with pytest.raises(IntegrityError):
        session.commit()


def test_created_at_cannot_precede_started_at(session: Session, make_campaign):
    c = make_campaign()
    session.add(_call(c.id, started_at=_T0, created_at=_T0 - timedelta(seconds=1)))
    with pytest.raises(IntegrityError):
        session.commit()


def test_foreign_key_is_enforced(session: Session):
    # No campaign with this id exists — the FK (via PRAGMA foreign_keys=ON) rejects it.
    session.add(_call(campaign_id=999_999))
    with pytest.raises(IntegrityError):
        session.commit()


def test_enum_check_rejects_unknown_status(session: Session, make_campaign):
    # Bypass the Python enum with raw SQL to exercise the DB-level enum CHECK.
    c = make_campaign()
    with pytest.raises(IntegrityError):
        session.execute(
            text(
                "INSERT INTO calls (campaign_id, caller_number, status, outcome, "
                "started_at, duration_sec, created_at) "
                "VALUES (:cid, '+1 (555) ***-0000', 'BOGUS', 'NOT_CONVERTED', :ts, 0, :ts)"
            ),
            {"cid": c.id, "ts": _T0},
        )
        session.commit()
