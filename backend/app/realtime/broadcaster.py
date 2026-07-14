"""In-memory async pub/sub for SSE fan-out.

A singleton holds a set of per-subscriber asyncio.Queues. publish() fans a
payload out to every queue; each SSE connection drains its own queue and cleans
it up on disconnect.

Deliberate limitation (say this in the review, CLAUDE.md §8/§15): this is
per-process, so it does NOT fan out across multiple backend replicas. It's the
first thing to fix at scale — swap the internals for Redis Pub/Sub (or a broker)
behind this same interface. The `subscribe`/`publish` surface is intentionally
tiny so that swap stays localised to this file.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager


class Broadcaster:
    def __init__(self, max_queue: int = 100) -> None:
        self._subscribers: set[asyncio.Queue[str]] = set()
        self._max_queue = max_queue

    async def publish(self, message: str) -> None:
        """Fan `message` out to all current subscribers.

        Uses non-blocking put: a slow/stuck consumer's full queue drops the
        message for that consumer rather than back-pressuring every other client
        or the simulator. A dropped live event is acceptable — the client
        refetches metrics on the next event and EventSource reconnects on gaps.
        """
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                pass  # drop for this slow consumer only

    @asynccontextmanager
    async def subscribe(self) -> AsyncIterator[asyncio.Queue[str]]:
        """Context-managed subscription: registers a queue and guarantees cleanup
        on disconnect so we never leak subscribers."""
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=self._max_queue)
        self._subscribers.add(queue)
        try:
            yield queue
        finally:
            self._subscribers.discard(queue)

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)


# Module-level singleton. Simulator publishes here; the SSE route subscribes.
broadcaster = Broadcaster()
