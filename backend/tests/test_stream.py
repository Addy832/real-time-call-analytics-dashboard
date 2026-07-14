"""Tests for the SSE endpoint's event generator (CLAUDE.md §6, §8).

We drive `_event_source` directly with a fake Request so we can assert the frame
protocol (retry preamble, event frames, keep-alive heartbeats) and the
disconnect-driven exit — without holding a real never-ending HTTP stream open.
"""

from __future__ import annotations

import asyncio

from app.api.routes import stream
from app.api.routes.stream import _event_source
from app.realtime.broadcaster import broadcaster


class _FakeRequest:
    """Reports connected for the first `alive_ticks` disconnect checks, then drops."""

    def __init__(self, alive_ticks: int) -> None:
        self._checks = 0
        self._alive_ticks = alive_ticks

    async def is_disconnected(self) -> bool:
        self._checks += 1
        return self._checks > self._alive_ticks


def test_event_source_emits_retry_then_call_frame():
    async def scenario() -> list[str]:
        gen = _event_source(_FakeRequest(alive_ticks=1))
        frames = [await gen.__anext__()]  # retry preamble (registers the queue)
        await broadcaster.publish("PAYLOAD")  # now a message is waiting
        frames.append(await gen.__anext__())  # event frame
        # Next loop: is_disconnected → True → generator stops.
        try:
            await gen.__anext__()
        except StopAsyncIteration:
            pass
        return frames

    frames = asyncio.run(scenario())
    assert frames[0] == "retry: 3000\n\n"
    assert frames[1] == "event: call\ndata: PAYLOAD\n\n"


def test_event_source_emits_keepalive_on_idle(monkeypatch):
    # Force the heartbeat timeout to fire immediately instead of after 15s.
    monkeypatch.setattr(stream, "_HEARTBEAT_SECONDS", 0.01)

    async def scenario() -> list[str]:
        gen = _event_source(_FakeRequest(alive_ticks=1))
        frames = [await gen.__anext__()]  # retry preamble
        # No publish → queue.get times out → comment/keep-alive frame.
        frames.append(await gen.__anext__())
        try:
            await gen.__anext__()
        except StopAsyncIteration:
            pass
        return frames

    frames = asyncio.run(scenario())
    assert frames[0] == "retry: 3000\n\n"
    assert frames[1] == ": keep-alive\n\n"


def test_event_source_exits_immediately_if_already_disconnected():
    async def scenario() -> list[str]:
        gen = _event_source(_FakeRequest(alive_ticks=0))  # disconnected on first check
        frames = [await gen.__anext__()]  # retry preamble still emitted
        try:
            await gen.__anext__()  # first loop check → disconnected → stop
        except StopAsyncIteration:
            pass
        return frames

    assert asyncio.run(scenario()) == ["retry: 3000\n\n"]
