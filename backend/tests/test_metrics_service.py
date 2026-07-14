"""Tests for MetricsService against a real (temp) SQLite DB.

We build a fully deterministic dataset so every count and rate is exact — this is
where we prove the SQL aggregation and the previous-period math (CLAUDE.md §4.6).
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.models.call import CallOutcome, CallStatus
from app.models.campaign import Source
from app.repositories.call_repository import CallFilters, CallRepository
from app.services.metrics_service import MetricsService

BASE = datetime(2024, 6, 15, 12, 0, 0)
CUR_START, CUR_END = BASE - timedelta(days=7), BASE
CURRENT_AT = BASE - timedelta(days=1)  # inside current window
PREVIOUS_AT = BASE - timedelta(days=8)  # inside previous window

CONNECTED_CONV = (CallStatus.CONNECTED, CallOutcome.CONVERTED)
CONNECTED_NOT = (CallStatus.CONNECTED, CallOutcome.NOT_CONVERTED)
MISSED = (CallStatus.MISSED, CallOutcome.NOT_CONVERTED)


@pytest.fixture
def dataset(session, make_campaign, make_call):
    """Alpha: 6 current (2 conv, 3 connected, 1 missed) + 4 previous (1 conv,...).
    Beta: 1 current converted. Lets us assert grouping, sorting, and deltas."""
    alpha = make_campaign("Alpha", Source.GOOGLE_ADS)
    beta = make_campaign("Beta", Source.FACEBOOK)

    def add(campaign, pair, at, n=1):
        for _ in range(n):
            make_call(campaign, pair[0], pair[1], at)

    # Alpha current window
    add(alpha, CONNECTED_CONV, CURRENT_AT, 2)
    add(alpha, CONNECTED_NOT, CURRENT_AT, 3)
    add(alpha, MISSED, CURRENT_AT, 1)
    # Alpha previous window
    add(alpha, CONNECTED_CONV, PREVIOUS_AT, 1)
    add(alpha, CONNECTED_NOT, PREVIOUS_AT, 2)
    add(alpha, MISSED, PREVIOUS_AT, 1)
    # Beta current window
    add(beta, CONNECTED_CONV, CURRENT_AT, 1)

    return {"alpha": alpha, "beta": beta}


@pytest.fixture
def service(session):
    return MetricsService(CallRepository(session))


def _filters(**kw):
    return CallFilters(start=CUR_START, end=CUR_END, **kw)


def test_summary_current_window(dataset, service):
    out = service.summary(_filters())
    cur = out.current
    assert cur.total_calls == 7  # 6 Alpha + 1 Beta
    assert cur.conversions == 3  # 2 Alpha + 1 Beta
    assert cur.missed == 1
    assert cur.connected == 6  # answered calls (status CONNECTED)
    assert cur.conversion_rate == pytest.approx(3 / 7)
    assert cur.missed_rate == pytest.approx(1 / 7)


def test_summary_previous_window_and_deltas(dataset, service):
    out = service.summary(_filters())
    assert out.previous.total_calls == 4  # Alpha previous only
    assert out.previous.conversions == 1
    # Deltas: current 7 vs previous 4.
    assert out.change.total_calls_pct == pytest.approx((7 - 4) / 4)
    assert out.change.conversions_pct == pytest.approx((3 - 1) / 1)
    assert out.change.conversion_rate_delta == pytest.approx(3 / 7 - 1 / 4)


def test_summary_pct_change_none_when_no_baseline(session, make_campaign, make_call, service):
    # Only current-window data → previous window is empty → pct change is None,
    # not a fake +100%/infinity.
    alpha = make_campaign("Alpha", Source.GOOGLE_ADS)
    make_call(alpha, *CONNECTED_CONV, CURRENT_AT)
    out = service.summary(_filters())
    assert out.previous.total_calls == 0
    assert out.change.total_calls_pct is None
    assert out.change.conversions_pct is None


def test_volume_buckets_sum_to_total(dataset, service):
    buckets = service.volume(_filters(), granularity="daily")
    # All current calls share one day → one bucket.
    assert len(buckets) == 1
    b = buckets[0]
    assert b.total == 7
    assert b.connected == 3  # display-connected (answered, not converted)
    assert b.missed == 1
    assert b.converted == 3
    # The invariant the stacked chart relies on:
    assert b.total == b.connected + b.missed + b.converted


def test_conversion_group_by_campaign_sorted_and_rated(dataset, service):
    rows = service.conversion(_filters(), group_by="campaign")
    assert [r.key for r in rows] == ["Alpha", "Beta"]  # sorted by total_calls desc
    alpha = rows[0]
    assert alpha.total_calls == 6
    assert alpha.conversions == 2
    assert alpha.conversion_rate == pytest.approx(2 / 6)  # total-calls denominator
    beta = rows[1]
    assert beta.conversion_rate == pytest.approx(1.0)


def test_conversion_group_by_source(dataset, service):
    rows = service.conversion(_filters(), group_by="source")
    by_key = {r.key: r for r in rows}
    assert by_key["GOOGLE_ADS"].total_calls == 6
    assert by_key["FACEBOOK"].total_calls == 1


def test_campaign_filter_narrows_results(dataset, service):
    rows = service.conversion(_filters(campaign_id=dataset["beta"].id), group_by="campaign")
    assert len(rows) == 1
    assert rows[0].key == "Beta"
