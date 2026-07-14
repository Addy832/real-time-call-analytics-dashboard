"""API-level smoke/contract tests via FastAPI TestClient.

Data is placed at 'now' so it falls inside the default trailing-7-day window.
The simulator is disabled (conftest) so counts stay stable during assertions.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.clock import utcnow
from app.main import app
from app.models.call import CallOutcome, CallStatus
from app.models.campaign import Source

RECENT = utcnow() - timedelta(hours=1)


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def seeded(make_campaign, make_call):
    c = make_campaign("Alpha", Source.GOOGLE_ADS)
    make_call(c, CallStatus.CONNECTED, CallOutcome.CONVERTED, RECENT)
    make_call(c, CallStatus.CONNECTED, CallOutcome.NOT_CONVERTED, RECENT)
    make_call(c, CallStatus.MISSED, CallOutcome.NOT_CONVERTED, RECENT)
    return c


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_list_campaigns(client, seeded):
    r = client.get("/api/campaigns")
    assert r.status_code == 200
    body = r.json()
    assert len(body) == 1
    assert body[0]["name"] == "Alpha"
    assert body[0]["source"] == "GOOGLE_ADS"


def test_list_calls_has_display_status(client, seeded):
    r = client.get("/api/calls")
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 3
    statuses = {item["display_status"] for item in body["items"]}
    assert statuses == {"converted", "connected", "missed"}
    # denormalised campaign name is present for the feed
    assert body["items"][0]["campaign_name"] == "Alpha"


def test_calls_filter_by_display_status(client, seeded):
    r = client.get("/api/calls", params={"call_status": "missed"})
    body = r.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["display_status"] == "missed"


def test_calls_invalid_status_is_422(client, seeded):
    r = client.get("/api/calls", params={"call_status": "bogus"})
    assert r.status_code == 422


def test_calls_pagination_cursor(client, seeded):
    first = client.get("/api/calls", params={"limit": 2}).json()
    assert len(first["items"]) == 2
    assert first["next_cursor"] is not None
    second = client.get("/api/calls", params={"limit": 2, "cursor": first["next_cursor"]}).json()
    assert len(second["items"]) == 1  # 3 total → 1 on second page
    # No overlap between pages.
    ids_1 = {i["id"] for i in first["items"]}
    ids_2 = {i["id"] for i in second["items"]}
    assert ids_1.isdisjoint(ids_2)


def test_summary_shape(client, seeded):
    r = client.get("/api/metrics/summary")
    assert r.status_code == 200
    body = r.json()
    assert body["current"]["total_calls"] == 3
    assert body["current"]["conversions"] == 1
    assert "previous" in body and "change" in body


def test_volume_and_conversion(client, seeded):
    v = client.get("/api/metrics/volume", params={"granularity": "daily"}).json()
    assert sum(b["total"] for b in v) == 3

    conv = client.get("/api/metrics/conversion", params={"group_by": "source"}).json()
    assert conv[0]["key"] == "GOOGLE_ADS"
    assert conv[0]["conversions"] == 1


# ---- error handling ---------------------------------------------------------


def test_start_after_end_is_422(client, seeded):
    # Inverted window is a client error, not a silent empty result (deps §6).
    start = utcnow().isoformat()
    end = (utcnow() - timedelta(days=1)).isoformat()
    r = client.get("/api/calls", params={"start": start, "end": end})
    assert r.status_code == 422
    assert "before" in r.json()["detail"]


def test_start_equal_end_is_422(client, seeded):
    ts = utcnow().isoformat()
    r = client.get("/api/metrics/summary", params={"start": ts, "end": ts})
    assert r.status_code == 422


def test_invalid_status_error_lists_valid_values(client, seeded):
    r = client.get("/api/calls", params={"call_status": "bogus"})
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert "connected" in detail and "missed" in detail and "converted" in detail


def test_empty_window_returns_empty_not_error(client, seeded):
    # A window that excludes everything is valid — empty list, HTTP 200.
    old_start = (utcnow() - timedelta(days=30)).isoformat()
    old_end = (utcnow() - timedelta(days=20)).isoformat()
    r = client.get("/api/calls", params={"start": old_start, "end": old_end})
    assert r.status_code == 200
    assert r.json()["items"] == []
