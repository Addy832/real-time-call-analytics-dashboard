"""Shared call-generation model used by BOTH the seeder and the live simulator.

Keeping the distributions in one place means the streamed calls are drawn from
the same reality as the historical ones (CLAUDE.md §9) — the demo stays coherent.

Each campaign has a distinct volume weight, miss rate, and connected→convert
rate so the conversion chart visibly differentiates campaigns.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime

from app.models.call import Call, CallOutcome, CallStatus
from app.models.campaign import Source


@dataclass(frozen=True)
class CampaignSpec:
    name: str
    source: Source
    weight: float  # relative call volume
    miss_rate: float  # P(call is MISSED)
    convert_rate: float  # P(CONVERTED | CONNECTED)


# 8 campaigns across 4 sources. Rates are intentionally spread so the charts
# have shape and give demo talking points (paid search converts well but has a
# higher miss rate at peak; organic converts modestly; direct is small but hot).
CAMPAIGN_SPECS: list[CampaignSpec] = [
    CampaignSpec("Spring Promo - Search", Source.GOOGLE_ADS, 1.6, 0.18, 0.34),
    CampaignSpec("Brand Terms - Search", Source.GOOGLE_ADS, 1.2, 0.12, 0.41),
    CampaignSpec("Competitor Terms", Source.GOOGLE_ADS, 0.8, 0.22, 0.19),
    CampaignSpec("Retargeting - Feed", Source.FACEBOOK, 1.3, 0.20, 0.22),
    CampaignSpec("Lookalike - Prospecting", Source.FACEBOOK, 1.0, 0.28, 0.14),
    CampaignSpec("Blog - Organic", Source.ORGANIC, 1.1, 0.10, 0.26),
    CampaignSpec("Local SEO", Source.ORGANIC, 0.7, 0.08, 0.30),
    CampaignSpec("Homepage - Direct", Source.DIRECT, 0.5, 0.09, 0.38),
]

# Relative call volume by hour of day (index 0..23). Biased to business hours;
# near-zero overnight. Multiplied by a weekday/weekend factor below.
_HOURLY_WEIGHTS = [
    0.2,
    0.1,
    0.1,
    0.1,
    0.1,
    0.2,
    0.5,
    1.2,
    2.5,
    3.5,
    4.0,
    4.2,
    3.8,
    4.0,
    4.2,
    3.9,
    3.2,
    2.4,
    1.6,
    1.0,
    0.8,
    0.6,
    0.4,
    0.3,
]


def make_rng(seed: int | None) -> random.Random:
    """Fixed-seed RNG for reproducible seeding; seed=None for live jitter."""
    return random.Random(seed)


def _masked_number(rng: random.Random) -> str:
    """PII is masked at ingestion — we never store full numbers (CLAUDE.md §5)."""
    return f"+1 (555) ***-{rng.randint(0, 9999):04d}"


def pick_campaign(rng: random.Random, campaign_ids: dict[str, int]) -> tuple[int, CampaignSpec]:
    """Weighted campaign pick. `campaign_ids` maps spec.name → db id."""
    spec = rng.choices(CAMPAIGN_SPECS, weights=[s.weight for s in CAMPAIGN_SPECS])[0]
    return campaign_ids[spec.name], spec


def build_call(
    rng: random.Random,
    campaign_id: int,
    spec: CampaignSpec,
    started_at: datetime,
    created_at: datetime,
) -> Call:
    """Draw a terminal call (status + outcome) for `spec` (CLAUDE.md §4.4 — every
    call is fully processed)."""
    if rng.random() < spec.miss_rate:
        status, outcome, duration = CallStatus.MISSED, CallOutcome.NOT_CONVERTED, 0
    else:
        status = CallStatus.CONNECTED
        converted = rng.random() < spec.convert_rate
        outcome = CallOutcome.CONVERTED if converted else CallOutcome.NOT_CONVERTED
        # Converted calls tend to run longer; missed calls are 0 by definition.
        duration = rng.randint(90, 420) if converted else rng.randint(20, 240)

    return Call(
        campaign_id=campaign_id,
        caller_number=_masked_number(rng),
        status=status,
        outcome=outcome,
        started_at=started_at,
        duration_sec=duration,
        created_at=created_at,
    )


def hour_weight(dt: datetime) -> float:
    """Volume multiplier for a timestamp: hour-of-day shape × weekday factor."""
    weekday_factor = 1.0 if dt.weekday() < 5 else 0.45  # quieter weekends
    return _HOURLY_WEIGHTS[dt.hour] * weekday_factor
