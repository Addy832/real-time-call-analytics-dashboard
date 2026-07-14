"""Calls route — paginated recent calls, newest first, honouring all filters."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import Filters, get_call_repo
from app.repositories.call_repository import CallRepository
from app.schemas.call import CallOut, CallPage

router = APIRouter(prefix="/api", tags=["calls"])


@router.get("/calls", response_model=CallPage)
def list_calls(
    filters: Filters,
    repo: Annotated[CallRepository, Depends(get_call_repo)],
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    cursor: Annotated[int | None, Query(description="id of last row from previous page")] = None,
) -> CallPage:
    rows, next_cursor = repo.list_page(filters, limit=limit, cursor=cursor)
    return CallPage(items=[CallOut.from_orm_call(c) for c in rows], next_cursor=next_cursor)
