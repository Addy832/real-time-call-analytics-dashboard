"""Unit tests for the domain definitions (CLAUDE.md §4.1, §4.2).

These are pure and fast — they prove the math before any HTTP is wired.
"""

from __future__ import annotations

import pytest

from app.models.call import CallOutcome, CallStatus
from app.services.conversion import (
    DisplayStatus,
    conversion_rate,
    derive_display_status,
    is_converted,
)


@pytest.mark.parametrize(
    ("status", "outcome", "expected"),
    [
        (CallStatus.MISSED, CallOutcome.NOT_CONVERTED, DisplayStatus.MISSED),
        (CallStatus.CONNECTED, CallOutcome.CONVERTED, DisplayStatus.CONVERTED),
        (CallStatus.CONNECTED, CallOutcome.NOT_CONVERTED, DisplayStatus.CONNECTED),
        # Defensive: a nonsensical (MISSED, CONVERTED) row still displays as missed.
        (CallStatus.MISSED, CallOutcome.CONVERTED, DisplayStatus.MISSED),
    ],
)
def test_derive_display_status(status, outcome, expected):
    assert derive_display_status(status, outcome) is expected


def test_is_converted_requires_both_dimensions():
    assert is_converted(CallStatus.CONNECTED, CallOutcome.CONVERTED) is True
    assert is_converted(CallStatus.CONNECTED, CallOutcome.NOT_CONVERTED) is False
    # A missed call is never a conversion, even if a bad row claims CONVERTED.
    assert is_converted(CallStatus.MISSED, CallOutcome.CONVERTED) is False


def test_conversion_rate_basic():
    assert conversion_rate(3, 12) == 0.25


def test_conversion_rate_guards_divide_by_zero():
    # 0 total calls → 0.0, never a ZeroDivisionError or NaN in a chart.
    assert conversion_rate(0, 0) == 0.0
    assert conversion_rate(5, 0) == 0.0
