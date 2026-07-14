"""All call DB access, including aggregations.

Aggregations (volume buckets, conversion grouping, summary) are done in SQL, not
by pulling rows into Python (CLAUDE.md §10) — this is the scalable, honest
pattern. The only Python-side arithmetic is the guarded conversion-rate ratio,
which is reused from services.conversion so the definition lives in one place.

SQLite note: time bucketing uses strftime() because SQLite has no date_trunc.
On Postgres this becomes date_trunc('hour'|'day', started_at); the swap is
localised to this file.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import Select, case, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.call import Call, CallOutcome, CallStatus
from app.models.campaign import Campaign
from app.services.conversion import DisplayStatus

# Reusable SQL predicates for the two "positive" display buckets. Defined once so
# every aggregation counts conversions/misses identically.
_IS_CONVERTED = (Call.status == CallStatus.CONNECTED) & (Call.outcome == CallOutcome.CONVERTED)
_IS_MISSED = Call.status == CallStatus.MISSED
_IS_DISPLAY_CONNECTED = (Call.status == CallStatus.CONNECTED) & (
    Call.outcome == CallOutcome.NOT_CONVERTED
)


@dataclass(frozen=True)
class CallFilters:
    """Shared list/metric filters (CLAUDE.md §6). `call_status` is the *display*
    status (connected|missed|converted), not the raw DB status."""

    start: datetime
    end: datetime
    campaign_id: int | None = None
    call_status: DisplayStatus | None = None


def _apply_filters(stmt: Select, f: CallFilters) -> Select:
    """Attach the shared WHERE clauses. Kept separate so list + aggregate queries
    filter identically — no drift between what the feed shows and what charts count."""
    stmt = stmt.where(Call.started_at >= f.start, Call.started_at < f.end)
    if f.campaign_id is not None:
        stmt = stmt.where(Call.campaign_id == f.campaign_id)
    if f.call_status is DisplayStatus.MISSED:
        stmt = stmt.where(_IS_MISSED)
    elif f.call_status is DisplayStatus.CONVERTED:
        stmt = stmt.where(_IS_CONVERTED)
    elif f.call_status is DisplayStatus.CONNECTED:
        stmt = stmt.where(_IS_DISPLAY_CONNECTED)
    return stmt


class CallRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    # ---- writes -------------------------------------------------------------

    def add(self, call: Call) -> Call:
        self._db.add(call)
        self._db.commit()
        self._db.refresh(call)
        return call

    # ---- list (cursor-paginated, newest first) ------------------------------

    def list_page(
        self, f: CallFilters, limit: int, cursor: int | None
    ) -> tuple[list[Call], int | None]:
        """Return (items, next_cursor). Cursor is the id of the last row seen.

        Rows are inserted in chronological order, so id order == time order;
        cursoring on id gives stable keyset pagination without OFFSET scans.
        """
        stmt = select(Call).options(joinedload(Call.campaign))
        stmt = _apply_filters(stmt, f)
        if cursor is not None:
            stmt = stmt.where(Call.id < cursor)
        # Fetch one extra to know whether another page exists.
        stmt = stmt.order_by(Call.id.desc()).limit(limit + 1)

        rows = list(self._db.scalars(stmt).all())
        next_cursor = rows[limit - 1].id if len(rows) > limit else None
        return rows[:limit], next_cursor

    def get_with_campaign(self, call_id: int) -> Call | None:
        stmt = select(Call).options(joinedload(Call.campaign)).where(Call.id == call_id)
        return self._db.scalars(stmt).first()

    # ---- aggregations -------------------------------------------------------

    def volume_buckets(self, f: CallFilters, granularity: str) -> list[dict]:
        """Time-bucketed counts. The three status columns are the mutually
        exclusive display buckets, so total == missed + connected + converted —
        exactly what a stacked volume chart needs."""
        # SQLite strftime formats. '%Y-%m-%dT%H:00' → hourly, '%Y-%m-%d' → daily.
        fmt = "%Y-%m-%dT%H:00" if granularity == "hourly" else "%Y-%m-%d"
        bucket = func.strftime(fmt, Call.started_at).label("bucket")

        stmt = select(
            bucket,
            func.count().label("total"),
            func.sum(case((_IS_DISPLAY_CONNECTED, 1), else_=0)).label("connected"),
            func.sum(case((_IS_MISSED, 1), else_=0)).label("missed"),
            func.sum(case((_IS_CONVERTED, 1), else_=0)).label("converted"),
        )
        stmt = _apply_filters(stmt, f).group_by(bucket).order_by(bucket)

        return [
            {
                "bucket": r.bucket,
                "total": r.total,
                "connected": int(r.connected or 0),
                "missed": int(r.missed or 0),
                "converted": int(r.converted or 0),
            }
            for r in self._db.execute(stmt).all()
        ]

    def conversion_groups(self, f: CallFilters, group_by: str) -> list[dict]:
        """Total + conversion counts grouped by source or campaign, sorted by
        total_calls desc. Rate is computed by the caller via the domain function."""
        if group_by == "campaign":
            key_col = Campaign.name.label("key")
        else:
            key_col = Campaign.source.label("key")

        stmt = select(
            key_col,
            func.count().label("total_calls"),
            func.sum(case((_IS_CONVERTED, 1), else_=0)).label("conversions"),
        ).join(Campaign, Campaign.id == Call.campaign_id)
        stmt = _apply_filters(stmt, f).group_by(key_col).order_by(func.count().desc())

        rows = self._db.execute(stmt).all()
        return [
            {
                # Source is an enum column; normalise to its string value for the key.
                "key": r.key.value if hasattr(r.key, "value") else str(r.key),
                "total_calls": r.total_calls,
                "conversions": int(r.conversions or 0),
            }
            for r in rows
        ]

    def summary_counts(self, f: CallFilters) -> dict:
        """Single-row rollup for a window. `connected` here means *answered*
        (status CONNECTED) — a KPI count — which differs from the volume chart's
        display-'connected'. Documented so the two aren't conflated."""
        stmt = select(
            func.count().label("total"),
            func.sum(case((Call.status == CallStatus.CONNECTED, 1), else_=0)).label("connected"),
            func.sum(case((_IS_MISSED, 1), else_=0)).label("missed"),
            func.sum(case((_IS_CONVERTED, 1), else_=0)).label("conversions"),
        )
        stmt = _apply_filters(stmt, f)
        r = self._db.execute(stmt).one()
        return {
            "total": r.total or 0,
            "connected": int(r.connected or 0),
            "missed": int(r.missed or 0),
            "conversions": int(r.conversions or 0),
        }
