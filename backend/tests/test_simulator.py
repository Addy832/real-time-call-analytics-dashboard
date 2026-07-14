"""Tests for the ingestion-stand-in simulator (CLAUDE.md §9).

Two concerns:
  1. `_create_call_json` — the blocking per-tick write + serialize, including the
     "not seeded yet" guard.
  2. `run_simulator` — the loop publishes to the broadcaster. We shim the module's
     `asyncio` so its sleeps are instant (no 2s warm-up / interval waits in tests).
"""

from __future__ import annotations

import asyncio
import contextlib
import json

from sqlalchemy.orm import Session

from app.data import simulator
from app.data.distributions import CAMPAIGN_SPECS
from app.data.seed import seed
from app.data.simulator import _create_call_json, run_simulator
from app.realtime.broadcaster import broadcaster


def test_create_call_json_returns_none_when_not_seeded():
    # Empty DB (autouse fresh_db) → no campaigns → skip, don't crash.
    assert _create_call_json() is None


def test_create_call_json_serializes_a_call(session: Session):
    # The simulator draws from the shared CAMPAIGN_SPECS, so it needs the seeded
    # spec campaigns present (it runs after seed() in the real app lifecycle).
    seed()
    payload = _create_call_json()
    assert payload is not None
    data = json.loads(payload)
    # Wire contract carries the derived display_status + denormalised campaign.
    assert data["display_status"] in {"connected", "converted", "missed"}
    assert data["campaign_name"] in {s.name for s in CAMPAIGN_SPECS}
    assert "source" in data and data["id"] is not None


class _InstantAsyncio:
    """Stand-in for the `asyncio` the simulator module reaches for: real behaviour
    except `sleep`, which returns immediately so the loop doesn't wait."""

    to_thread = staticmethod(asyncio.to_thread)

    @staticmethod
    async def sleep(_seconds: float) -> None:
        await asyncio.sleep(0)  # yield control without wall-clock delay


def test_run_simulator_publishes_to_broadcaster(monkeypatch):
    monkeypatch.setattr(simulator, "asyncio", _InstantAsyncio())
    monkeypatch.setattr(simulator, "_create_call_json", lambda: "PAYLOAD")

    async def scenario() -> str:
        async with broadcaster.subscribe() as q:
            task = asyncio.create_task(run_simulator())
            try:
                return await asyncio.wait_for(q.get(), timeout=2)
            finally:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

    assert asyncio.run(scenario()) == "PAYLOAD"
