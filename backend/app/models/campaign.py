"""Campaign ORM model and the Source enum.

A campaign rolls up under a Source (e.g. "Spring Promo - Search" under GOOGLE_ADS).
The dashboard exposes both levels because managers act on individual campaigns
(see CLAUDE.md §4.3).
"""

from __future__ import annotations

import enum
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Source(enum.StrEnum):
    """Traffic source a campaign belongs to. StrEnum so it serialises as its value."""

    GOOGLE_ADS = "GOOGLE_ADS"
    FACEBOOK = "FACEBOOK"
    ORGANIC = "ORGANIC"
    DIRECT = "DIRECT"


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # create_constraint=True → DB CHECK (source IN (...)); a bad source can't be stored.
    source: Mapped[Source] = mapped_column(
        SAEnum(Source, name="source", create_constraint=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    calls: Mapped[list[Call]] = relationship(back_populates="campaign")  # noqa: F821
