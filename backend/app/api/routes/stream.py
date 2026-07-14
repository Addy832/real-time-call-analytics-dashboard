"""SSE endpoint. Emits `event: call` with a serialized Call whenever the
simulator processes a new one (CLAUDE.md §6, §8).

SSE (not WebSockets) because the dashboard is server→client only: EventSource is
plain HTTP with built-in auto-reconnect, and there's no client→server channel to
justify a bidirectional protocol.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.realtime.broadcaster import broadcaster

router = APIRouter(prefix="/api", tags=["stream"])

# Heartbeat cadence. SSE comments (": ...") keep the connection and any proxies
# alive during quiet periods and let us notice client disconnects promptly.
_HEARTBEAT_SECONDS = 15.0


async def _event_source(request: Request) -> AsyncIterator[str]:
    async with broadcaster.subscribe() as queue:
        # Tell EventSource how long to wait before reconnecting after a drop.
        yield "retry: 3000\n\n"
        while True:
            if await request.is_disconnected():
                break
            try:
                payload = await asyncio.wait_for(queue.get(), timeout=_HEARTBEAT_SECONDS)
            except TimeoutError:
                yield ": keep-alive\n\n"  # comment frame; ignored by EventSource
                continue
            yield f"event: call\ndata: {payload}\n\n"


@router.get("/stream")
async def stream(request: Request) -> StreamingResponse:
    return StreamingResponse(
        _event_source(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # disable proxy buffering (e.g. nginx) for SSE
        },
    )
