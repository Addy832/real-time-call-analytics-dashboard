"""THE domain definitions. Conversion and display-status logic live here and
nowhere else (CLAUDE.md §3, §4.1, §4.2). Routes and charts consume these — they
never inline `if outcome == "converted"`.

Definitions
-----------
Converted call
    A CONNECTED call that reached a successful business outcome (booked
    appointment / qualified lead). We model only the boolean in the MVP, not
    *what* the outcome was.

Conversion rate = converted_calls / total_calls
    Denominator is *total* calls, not *connected* calls. This is a deliberate
    marketing-facing choice: a missed call is a lost opportunity and *should*
    drag the rate down. The alternative denominator (/ connected_calls, i.e.
    "of the calls we answered, how many converted") is a call-centre efficiency
    metric — useful, but not the number a marketing manager acts on. We expose
    the total-calls version; the connected-calls version would be a one-line
    addition here if the product later wanted both.
"""

from __future__ import annotations

import enum

from app.models.call import CallOutcome, CallStatus


class DisplayStatus(enum.StrEnum):
    """What the live feed shows — a single collapsed view of the two dimensions."""

    MISSED = "missed"
    CONVERTED = "converted"
    CONNECTED = "connected"


def derive_display_status(status: CallStatus, outcome: CallOutcome) -> DisplayStatus:
    """Collapse (status, outcome) into the display status (CLAUDE.md §4.1).

    - missed     → not answered
    - converted  → answered AND produced a business result
    - connected  → answered but did not convert
    """
    if status == CallStatus.MISSED:
        return DisplayStatus.MISSED
    if outcome == CallOutcome.CONVERTED:
        return DisplayStatus.CONVERTED
    return DisplayStatus.CONNECTED


def is_converted(status: CallStatus, outcome: CallOutcome) -> bool:
    """A converted call must be BOTH connected and CONVERTED.

    Encodes the §4.1 invariant defensively: even if a bad row had
    (MISSED, CONVERTED), we never count it as a conversion.
    """
    return status == CallStatus.CONNECTED and outcome == CallOutcome.CONVERTED


def conversion_rate(conversions: int, total_calls: int) -> float:
    """Guarded ratio. 0 total calls → 0.0 (no divide-by-zero, no NaN in charts)."""
    if total_calls <= 0:
        return 0.0
    return conversions / total_calls
