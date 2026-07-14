"""Background task that emits one new call every few seconds.

This is the stand-in for a real ingestion pipeline (in production: Kafka → stream
processor → OLTP write, CLAUDE.md §9/§15). It writes a call via the repository
and publishes the serialized Call to the broadcaster, which the SSE route relays.

DB access in SQLAlchemy is blocking, so the actual write runs in a threadpool
(asyncio.to_thread) to avoid stalling the event loop that serves SSE clients.
"""

from __future__ import annotations

import asyncio

from app.core.clock import utcnow
from app.core.config import settings
from app.core.database import SessionLocal
from app.data.distributions import build_call, make_rng, pick_campaign
from app.models.campaign import Campaign
from app.realtime.broadcaster import broadcaster
from app.repositories.call_repository import CallRepository
from app.schemas.call import CallOut


def _create_call_json() -> str | None:
    """Blocking: create one 'now' call and return its serialized CallOut JSON.

    Returns None if the DB has no campaigns yet (not seeded) — the caller skips.
    """
    rng = make_rng(None)  # live randomness, not the reproducible seed
    with SessionLocal() as db:
        campaign_ids = {c.name: c.id for c in db.query(Campaign).all()}
        if not campaign_ids:
            return None

        campaign_id, spec = pick_campaign(rng, campaign_ids)
        now = utcnow()
        call = build_call(rng, campaign_id, spec, started_at=now, created_at=now)

        repo = CallRepository(db)
        repo.add(call)
        # Reload with campaign eager-loaded so the payload carries name/source.
        stored = repo.get_with_campaign(call.id)
        return CallOut.from_orm_call(stored).model_dump_json()


async def run_simulator() -> None:
    """Loop until cancelled (on app shutdown), publishing a call each tick."""
    rng = make_rng(None)
    # Small warm-up so the first event lands after the client has connected.
    await asyncio.sleep(2.0)
    while True:
        # Jitter ±50% so the feed doesn't tick like a metronome in the demo.
        interval = settings.sim_interval_seconds * rng.uniform(0.5, 1.5)
        await asyncio.sleep(interval)
        payload = await asyncio.to_thread(_create_call_json)
        if payload is not None:
            await broadcaster.publish(payload)
