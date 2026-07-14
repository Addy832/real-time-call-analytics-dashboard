"""Unit tests for the shared call-generation model (CLAUDE.md §9).

These are pure and deterministic: we drive `build_call` with a scripted RNG so we
can assert each terminal (status, outcome) branch exactly, and we pin the
business-hours/weekday shaping in `hour_weight`.
"""

from __future__ import annotations

import re
from datetime import datetime

from app.data.distributions import (
    CAMPAIGN_SPECS,
    CampaignSpec,
    build_call,
    hour_weight,
    make_rng,
    pick_campaign,
)
from app.models.call import CallOutcome, CallStatus
from app.models.campaign import Source


class _SeqRng:
    """Scripted RNG: pops predetermined values so branch selection is exact.

    Only the methods `build_call`/`pick_campaign` actually call are implemented.
    """

    def __init__(self, randoms: list[float], randints: list[int]) -> None:
        self._randoms = list(randoms)
        self._randints = list(randints)

    def random(self) -> float:
        return self._randoms.pop(0)

    def randint(self, a: int, b: int) -> int:
        return self._randints.pop(0) if self._randints else a

    def choices(self, seq, weights):  # noqa: ANN001 - test stub
        return [seq[0]]


_SPEC = CampaignSpec("Test", Source.GOOGLE_ADS, weight=1.0, miss_rate=0.5, convert_rate=0.5)
_TS = datetime(2024, 1, 1, 10, 0, 0)


def test_make_rng_is_reproducible_with_a_seed():
    a, b = make_rng(42), make_rng(42)
    assert [a.random() for _ in range(5)] == [b.random() for _ in range(5)]


def test_make_rng_none_still_returns_usable_rng():
    # Live simulator passes seed=None for real jitter — must still work.
    assert 0.0 <= make_rng(None).random() < 1.0


def test_build_call_missed_branch():
    # random()=0.0 < miss_rate → MISSED, always NOT_CONVERTED, zero duration.
    call = build_call(
        _SeqRng([0.0], [1234]), campaign_id=7, spec=_SPEC, started_at=_TS, created_at=_TS
    )
    assert call.status is CallStatus.MISSED
    assert call.outcome is CallOutcome.NOT_CONVERTED
    assert call.duration_sec == 0
    assert call.campaign_id == 7


def test_build_call_connected_converted_branch():
    # random()=0.9 (not missed), then 0.0 < convert_rate → CONVERTED.
    call = build_call(
        _SeqRng([0.9, 0.0], [300, 4821]), campaign_id=1, spec=_SPEC, started_at=_TS, created_at=_TS
    )
    assert call.status is CallStatus.CONNECTED
    assert call.outcome is CallOutcome.CONVERTED
    assert call.duration_sec == 300  # converted duration draw


def test_build_call_connected_not_converted_branch():
    # random()=0.9 (not missed), then 0.9 >= convert_rate → NOT_CONVERTED.
    call = build_call(
        _SeqRng([0.9, 0.9], [100, 55]), campaign_id=1, spec=_SPEC, started_at=_TS, created_at=_TS
    )
    assert call.status is CallStatus.CONNECTED
    assert call.outcome is CallOutcome.NOT_CONVERTED
    assert call.duration_sec == 100


def test_build_call_masks_the_caller_number():
    # PII masking (CLAUDE.md §5): we never store a full number.
    call = build_call(
        _SeqRng([0.0], [42]), campaign_id=1, spec=_SPEC, started_at=_TS, created_at=_TS
    )
    assert re.fullmatch(r"\+1 \(555\) \*\*\*-\d{4}", call.caller_number)
    assert call.caller_number.endswith("0042")  # zero-padded to 4 digits


def test_pick_campaign_returns_matching_id_for_spec():
    ids = {spec.name: i for i, spec in enumerate(CAMPAIGN_SPECS, start=1)}
    campaign_id, spec = pick_campaign(make_rng(1), ids)
    assert spec in CAMPAIGN_SPECS
    assert ids[spec.name] == campaign_id


def test_hour_weight_weekday_vs_weekend():
    # 2024-01-01 is a Monday (weekday), 2024-01-06 is a Saturday (weekend).
    weekday = hour_weight(datetime(2024, 1, 1, 11))
    weekend = hour_weight(datetime(2024, 1, 6, 11))
    assert weekday > 0
    # Weekend factor is 0.45× the weekday shape for the same hour.
    assert weekend == weekday * 0.45


def test_hour_weight_overnight_is_low_relative_to_peak():
    peak = hour_weight(datetime(2024, 1, 1, 11))  # late morning peak
    overnight = hour_weight(datetime(2024, 1, 1, 3))  # 3am
    assert overnight < peak


def test_specs_span_multiple_sources_and_have_distinct_rates():
    # The charts need shape: >1 source and non-uniform convert rates (CLAUDE.md §9).
    assert len({s.source for s in CAMPAIGN_SPECS}) >= 3
    assert len({s.convert_rate for s in CAMPAIGN_SPECS}) > 1
