"""Campaign response schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from app.models.campaign import Source


class CampaignOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    source: Source
