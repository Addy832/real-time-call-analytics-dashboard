"""Pydantic field-validation tests: the response schemas reject impossible values
(negative counts, out-of-range rates, empty caller number) at construction time,
so an aggregation bug fails loudly instead of rendering a broken chart.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from pydantic import ValidationError

from app.models.call import CallOutcome, CallStatus
from app.schemas.call import CallOut
from app.schemas.metrics import ConversionRow, SummaryWindow


def test_summary_window_rejects_negative_count():
    with pytest.raises(ValidationError):
        SummaryWindow(
            total_calls=-1,
            connected=0,
            missed=0,
            conversions=0,
            conversion_rate=0.0,
            missed_rate=0.0,
        )


def test_summary_window_rejects_rate_above_one():
    with pytest.raises(ValidationError):
        SummaryWindow(
            total_calls=10,
            connected=10,
            missed=0,
            conversions=5,
            conversion_rate=1.5,  # impossible: > 100%
            missed_rate=0.0,
        )


def test_conversion_row_accepts_boundary_rate():
    # 0.0 and 1.0 are valid (all/none converted); the guard is exclusive only outside [0, 1].
    row = ConversionRow(key="GOOGLE_ADS", total_calls=4, conversions=4, conversion_rate=1.0)
    assert row.conversion_rate == 1.0


def test_call_out_rejects_negative_duration():
    with pytest.raises(ValidationError):
        CallOut(
            id=1,
            campaign_id=1,
            caller_number="+1 (555) ***-0000",
            status=CallStatus.CONNECTED,
            outcome=CallOutcome.NOT_CONVERTED,
            started_at=datetime(2026, 1, 1),
            duration_sec=-5,
            created_at=datetime(2026, 1, 1),
        )


def test_call_out_rejects_empty_caller_number():
    with pytest.raises(ValidationError):
        CallOut(
            id=1,
            campaign_id=1,
            caller_number="",
            status=CallStatus.MISSED,
            outcome=CallOutcome.NOT_CONVERTED,
            started_at=datetime(2026, 1, 1),
            duration_sec=0,
            created_at=datetime(2026, 1, 1),
        )
