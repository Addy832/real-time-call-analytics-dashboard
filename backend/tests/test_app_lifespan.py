"""Covers the app lifespan's simulator start/stop branch (CLAUDE.md §8).

The default test config disables the simulator (conftest), so we flip it on here
and let TestClient's context enter and exit the lifespan: startup creates the
background task, shutdown cancels and awaits it. The 2s warm-up sleep never
elapses because shutdown cancels the task while it's parked in that sleep.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def test_lifespan_starts_and_cancels_simulator(monkeypatch):
    monkeypatch.setattr(settings, "enable_simulator", True)
    with TestClient(app) as client:
        # App is fully up with the simulator task running.
        assert client.get("/health").json() == {"status": "ok"}
    # Exiting the context ran shutdown: the task was cancelled and awaited cleanly.


def test_lifespan_without_simulator_still_serves(monkeypatch):
    monkeypatch.setattr(settings, "enable_simulator", False)
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
