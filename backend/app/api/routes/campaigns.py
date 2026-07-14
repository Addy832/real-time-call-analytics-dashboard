"""Campaigns route — powers the filter dropdown."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_campaign_repo
from app.repositories.campaign_repository import CampaignRepository
from app.schemas.campaign import CampaignOut

router = APIRouter(prefix="/api", tags=["campaigns"])


@router.get("/campaigns", response_model=list[CampaignOut])
def list_campaigns(
    repo: Annotated[CampaignRepository, Depends(get_campaign_repo)],
) -> list[CampaignOut]:
    return [CampaignOut.model_validate(c) for c in repo.list_all()]
