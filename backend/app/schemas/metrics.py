"""Metrics response schemas (volume, conversion, summary)."""

from __future__ import annotations

from pydantic import BaseModel, Field

# Counts can't be negative; rates are fractions in [0, 1]. These validate on model
# construction, so a bug in the SQL aggregation surfaces as a loud error instead of
# a nonsensical chart. `ge`/`le` = greater/less-than-or-equal.
NonNegInt = Field(ge=0)
Rate = Field(ge=0.0, le=1.0)


class VolumeBucket(BaseModel):
    """One time bucket. `bucket` is an ISO-ish label (hour or day)."""

    bucket: str
    total: int = NonNegInt
    connected: int = NonNegInt
    missed: int = NonNegInt
    converted: int = NonNegInt


class ConversionRow(BaseModel):
    """Conversion metrics grouped by source or campaign."""

    key: str
    total_calls: int = NonNegInt
    conversions: int = NonNegInt
    conversion_rate: float = Rate


class SummaryWindow(BaseModel):
    """Top-line KPIs for a single window."""

    total_calls: int = NonNegInt
    connected: int = NonNegInt
    missed: int = NonNegInt
    conversions: int = NonNegInt
    conversion_rate: float = Rate
    missed_rate: float = Rate


class SummaryChange(BaseModel):
    """Deltas vs the immediately-prior equal window (CLAUDE.md §4.6).

    Percentage fields are fractional (0.18 == +18%); rate fields are absolute
    point deltas so a 12%→15% move reads as +0.03, not a percentage-of-percentage.
    """

    total_calls_pct: float | None
    conversions_pct: float | None
    conversion_rate_delta: float
    missed_rate_delta: float


class SummaryOut(BaseModel):
    current: SummaryWindow
    previous: SummaryWindow
    change: SummaryChange
