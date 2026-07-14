"""Metrics routes — volume, conversion, summary. Thin: parse → service → schema."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.api.deps import Filters, get_metrics_service
from app.schemas.metrics import ConversionRow, SummaryOut, VolumeBucket
from app.services.metrics_service import MetricsService

router = APIRouter(prefix="/api/metrics", tags=["metrics"])


@router.get("/volume", response_model=list[VolumeBucket])
def volume(
    filters: Filters,
    service: Annotated[MetricsService, Depends(get_metrics_service)],
    granularity: Annotated[Literal["hourly", "daily"], Query()] = "daily",
) -> list[VolumeBucket]:
    return service.volume(filters, granularity)


@router.get("/conversion", response_model=list[ConversionRow])
def conversion(
    filters: Filters,
    service: Annotated[MetricsService, Depends(get_metrics_service)],
    group_by: Annotated[Literal["source", "campaign"], Query()] = "campaign",
) -> list[ConversionRow]:
    return service.conversion(filters, group_by)


@router.get("/summary", response_model=SummaryOut)
def summary(
    filters: Filters,
    service: Annotated[MetricsService, Depends(get_metrics_service)],
) -> SummaryOut:
    return service.summary(filters)
