"""Shared FastAPI dependencies: DB session, filter parsing, and service wiring.

Parsing the shared filter params (CLAUDE.md §6) once here keeps every list/metric
route thin and guarantees they interpret the same query string identically.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.database import get_db
from app.repositories.call_repository import CallFilters, CallRepository
from app.repositories.campaign_repository import CampaignRepository
from app.services.conversion import DisplayStatus
from app.services.metrics_service import MetricsService

DEFAULT_WINDOW_DAYS = 7  # CLAUDE.md §4.5


def common_filters(
    start: Annotated[datetime | None, Query(description="ISO datetime, default now−7d")] = None,
    end: Annotated[datetime | None, Query(description="ISO datetime, default now")] = None,
    campaign_id: Annotated[int | None, Query()] = None,
    call_status: Annotated[
        str | None, Query(description="display status: connected|missed|converted")
    ] = None,
) -> CallFilters:
    now = utcnow()
    end = end or now
    start = start or (end - timedelta(days=DEFAULT_WINDOW_DAYS))
    if start >= end:
        raise HTTPException(status_code=422, detail="`start` must be before `end`.")

    status_enum: DisplayStatus | None = None
    if call_status is not None:
        try:
            status_enum = DisplayStatus(call_status)
        except ValueError:
            valid = ", ".join(s.value for s in DisplayStatus)
            raise HTTPException(
                status_code=422, detail=f"Invalid call_status. Expected one of: {valid}."
            ) from None

    return CallFilters(start=start, end=end, campaign_id=campaign_id, call_status=status_enum)


# ---- repository / service providers -----------------------------------------


def get_call_repo(db: Annotated[Session, Depends(get_db)]) -> CallRepository:
    return CallRepository(db)


def get_campaign_repo(db: Annotated[Session, Depends(get_db)]) -> CampaignRepository:
    return CampaignRepository(db)


def get_metrics_service(
    calls: Annotated[CallRepository, Depends(get_call_repo)],
) -> MetricsService:
    return MetricsService(calls)


Filters = Annotated[CallFilters, Depends(common_filters)]
