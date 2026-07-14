"""All campaign DB access. No queries outside this module (CLAUDE.md §7, §10)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.campaign import Campaign


class CampaignRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def list_all(self) -> list[Campaign]:
        stmt = select(Campaign).order_by(Campaign.name)
        return list(self._db.scalars(stmt).all())

    def get(self, campaign_id: int) -> Campaign | None:
        return self._db.get(Campaign, campaign_id)
