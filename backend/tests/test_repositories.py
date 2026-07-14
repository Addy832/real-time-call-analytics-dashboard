"""Repository-layer tests (CLAUDE.md §7, §10).

Covers the write path, the campaign-loaded single fetch, the display-status
filter branches (converted / connected) that the API tests don't exercise, and
the campaign repository's `get`.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.models.call import Call, CallOutcome, CallStatus
from app.models.campaign import Source
from app.repositories.call_repository import CallFilters, CallRepository
from app.repositories.campaign_repository import CampaignRepository
from app.services.conversion import DisplayStatus

_NOW = utcnow()
_WINDOW = CallFilters(start=_NOW - timedelta(days=7), end=_NOW + timedelta(minutes=1))


def _filters(**kw) -> CallFilters:
    base = dict(start=_WINDOW.start, end=_WINDOW.end)
    base.update(kw)
    return CallFilters(**base)


def test_add_assigns_id_and_persists(session: Session, make_campaign):
    repo = CallRepository(session)
    campaign = make_campaign()
    call = Call(
        campaign_id=campaign.id,
        caller_number="+1 (555) ***-0001",
        status=CallStatus.CONNECTED,
        outcome=CallOutcome.CONVERTED,
        started_at=_NOW - timedelta(hours=1),
        duration_sec=120,
        created_at=_NOW - timedelta(hours=1),
    )
    stored = repo.add(call)
    assert stored.id is not None


def test_get_with_campaign_eager_loads_campaign(session: Session, make_campaign, make_call):
    campaign = make_campaign("Alpha", Source.FACEBOOK)
    call = make_call(
        campaign, CallStatus.CONNECTED, CallOutcome.CONVERTED, _NOW - timedelta(hours=1)
    )
    repo = CallRepository(session)
    loaded = repo.get_with_campaign(call.id)
    assert loaded is not None
    assert loaded.campaign.name == "Alpha"
    assert loaded.campaign.source is Source.FACEBOOK


def test_get_with_campaign_returns_none_when_missing(session: Session):
    assert CallRepository(session).get_with_campaign(999_999) is None


def test_list_page_filters_by_display_converted(session: Session, make_campaign, make_call):
    c = make_campaign()
    make_call(c, CallStatus.CONNECTED, CallOutcome.CONVERTED, _NOW - timedelta(hours=1))
    make_call(c, CallStatus.CONNECTED, CallOutcome.NOT_CONVERTED, _NOW - timedelta(hours=1))
    make_call(c, CallStatus.MISSED, CallOutcome.NOT_CONVERTED, _NOW - timedelta(hours=1))
    repo = CallRepository(session)

    items, _ = repo.list_page(_filters(call_status=DisplayStatus.CONVERTED), limit=50, cursor=None)
    assert len(items) == 1
    assert items[0].status is CallStatus.CONNECTED
    assert items[0].outcome is CallOutcome.CONVERTED


def test_list_page_filters_by_display_connected(session: Session, make_campaign, make_call):
    c = make_campaign()
    make_call(c, CallStatus.CONNECTED, CallOutcome.CONVERTED, _NOW - timedelta(hours=1))
    make_call(c, CallStatus.CONNECTED, CallOutcome.NOT_CONVERTED, _NOW - timedelta(hours=1))
    make_call(c, CallStatus.MISSED, CallOutcome.NOT_CONVERTED, _NOW - timedelta(hours=1))
    repo = CallRepository(session)

    # Display 'connected' = answered but NOT converted — excludes converted + missed.
    items, _ = repo.list_page(_filters(call_status=DisplayStatus.CONNECTED), limit=50, cursor=None)
    assert len(items) == 1
    assert items[0].status is CallStatus.CONNECTED
    assert items[0].outcome is CallOutcome.NOT_CONVERTED


def test_campaign_repo_get_and_list(session: Session, make_campaign):
    made = make_campaign("Beta", Source.ORGANIC)
    repo = CampaignRepository(session)
    assert repo.get(made.id).name == "Beta"
    assert repo.get(999_999) is None
    assert [c.name for c in repo.list_all()] == ["Beta"]
