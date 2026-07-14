"""Metrics business logic: volume shaping, conversion grouping with rates, and
the summary + previous-period comparison (CLAUDE.md §4.6).

The service owns *composition and math*; the repository owns *SQL*. Rates always
go through services.conversion so the definition stays in one place.
"""

from __future__ import annotations

from app.repositories.call_repository import CallFilters, CallRepository
from app.schemas.metrics import (
    ConversionRow,
    SummaryChange,
    SummaryOut,
    SummaryWindow,
    VolumeBucket,
)
from app.services.conversion import conversion_rate


class MetricsService:
    def __init__(self, calls: CallRepository) -> None:
        self._calls = calls

    def volume(self, f: CallFilters, granularity: str) -> list[VolumeBucket]:
        rows = self._calls.volume_buckets(f, granularity)
        return [VolumeBucket(**row) for row in rows]

    def conversion(self, f: CallFilters, group_by: str) -> list[ConversionRow]:
        rows = self._calls.conversion_groups(f, group_by)
        return [
            ConversionRow(
                key=row["key"],
                total_calls=row["total_calls"],
                conversions=row["conversions"],
                conversion_rate=conversion_rate(row["conversions"], row["total_calls"]),
            )
            for row in rows
        ]

    def summary(self, f: CallFilters) -> SummaryOut:
        """KPIs for the window plus the immediately-prior equal window, with deltas."""
        current = self._window(f)

        # Previous window = same duration ending exactly where the current begins.
        span = f.end - f.start
        prev_filters = CallFilters(
            start=f.start - span,
            end=f.start,
            campaign_id=f.campaign_id,
            call_status=f.call_status,
        )
        previous = self._window(prev_filters)

        return SummaryOut(
            current=current,
            previous=previous,
            change=self._change(current, previous),
        )

    # ---- internals ----------------------------------------------------------

    def _window(self, f: CallFilters) -> SummaryWindow:
        c = self._calls.summary_counts(f)
        total = c["total"]
        return SummaryWindow(
            total_calls=total,
            connected=c["connected"],
            missed=c["missed"],
            conversions=c["conversions"],
            conversion_rate=conversion_rate(c["conversions"], total),
            missed_rate=conversion_rate(c["missed"], total),  # same guarded ratio shape
        )

    @staticmethod
    def _pct_change(current: int, previous: int) -> float | None:
        """Fractional growth (0.18 == +18%). None when there's no baseline —
        the frontend renders that as "—" rather than a fake +100%/∞."""
        if previous == 0:
            return None
        return (current - previous) / previous

    def _change(self, current: SummaryWindow, previous: SummaryWindow) -> SummaryChange:
        return SummaryChange(
            total_calls_pct=self._pct_change(current.total_calls, previous.total_calls),
            conversions_pct=self._pct_change(current.conversions, previous.conversions),
            # Rates are already fractions, so compare as absolute point deltas.
            conversion_rate_delta=current.conversion_rate - previous.conversion_rate,
            missed_rate_delta=current.missed_rate - previous.missed_rate,
        )
