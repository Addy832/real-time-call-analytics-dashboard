"""Seed the DB with realistic historical calls.

Run: `python -m app.data.seed` (from backend/).

We generate ~15 days of history (not just the 7 the dashboard defaults to) so the
previous-period comparison (CLAUDE.md §4.6) has a real prior window to compare
against. Volume is biased toward business hours and weekdays; each campaign uses
its own distinct rates. A fixed RNG seed makes the demo reproducible.
"""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy import delete

from app.core.clock import utcnow
from app.core.database import SessionLocal, create_all
from app.data.distributions import (
    CAMPAIGN_SPECS,
    build_call,
    hour_weight,
    make_rng,
)
from app.models.call import Call
from app.models.campaign import Campaign

DAYS_OF_HISTORY = 15
# Expected calls per hour = hour_weight × this scale. Tuned for chart-worthy volume.
VOLUME_SCALE = 2.0
RANDOM_SEED = 42


def seed() -> int:
    create_all()
    rng = make_rng(RANDOM_SEED)
    now = utcnow()

    with SessionLocal() as db:
        # Idempotent: wipe and rebuild so re-running gives the same reproducible set.
        db.execute(delete(Call))
        db.execute(delete(Campaign))
        db.commit()

        # Insert campaigns first to get their ids.
        campaigns = [
            Campaign(name=s.name, source=s.source, created_at=now - timedelta(days=DAYS_OF_HISTORY))
            for s in CAMPAIGN_SPECS
        ]
        db.add_all(campaigns)
        db.commit()
        campaign_ids = {c.name: c.id for c in campaigns}
        spec_by_name = {s.name: s for s in CAMPAIGN_SPECS}

        calls: list[Call] = []
        start_day = (now - timedelta(days=DAYS_OF_HISTORY)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        for day_offset in range(DAYS_OF_HISTORY + 1):
            day = start_day + timedelta(days=day_offset)
            for hour in range(24):
                slot = day.replace(hour=hour)
                if slot >= now:
                    continue  # don't generate calls in the future
                expected = hour_weight(slot) * VOLUME_SCALE
                # Fractional expectation → integer count (floor + Bernoulli remainder).
                count = int(expected) + (1 if rng.random() < (expected - int(expected)) else 0)
                for _ in range(count):
                    ts = slot + timedelta(minutes=rng.randint(0, 59), seconds=rng.randint(0, 59))
                    if ts >= now:
                        continue
                    spec = rng.choices(CAMPAIGN_SPECS, weights=[s.weight for s in CAMPAIGN_SPECS])[
                        0
                    ]
                    # created_at == started_at for history so "recent" ordering is chronological.
                    calls.append(
                        build_call(rng, campaign_ids[spec.name], spec_by_name[spec.name], ts, ts)
                    )

        # Insert in chronological order so row id order matches time order — this
        # lets the calls feed use cheap keyset (id-cursor) pagination.
        calls.sort(key=lambda c: c.started_at)
        db.add_all(calls)
        db.commit()
        return len(calls)


if __name__ == "__main__":
    n = seed()
    print(f"Seeded {n} calls across {len(CAMPAIGN_SPECS)} campaigns.")
