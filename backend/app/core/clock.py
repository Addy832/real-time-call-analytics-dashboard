"""Time helper.

We store and compute in *naive UTC* (SQLite DateTime columns are naive). This
returns naive UTC without the deprecated datetime.utcnow(), so we get one honest
definition of "now" used by the seeder, simulator, and filter defaults.
"""

from __future__ import annotations

from datetime import UTC, datetime


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)
