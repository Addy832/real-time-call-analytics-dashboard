"""Tests for the in-memory SSE broadcaster (CLAUDE.md §8).

No pytest-asyncio dependency: each test drives an async scenario via
`asyncio.run`, so queues are created and drained inside a single event loop.
"""

from __future__ import annotations

import asyncio

from app.realtime.broadcaster import Broadcaster


def test_publish_reaches_a_subscriber():
    async def scenario() -> str:
        b = Broadcaster()
        async with b.subscribe() as q:
            assert b.subscriber_count == 1
            await b.publish("hello")
            return await asyncio.wait_for(q.get(), timeout=1)

    assert asyncio.run(scenario()) == "hello"


def test_subscribe_cleans_up_on_exit():
    async def scenario() -> int:
        b = Broadcaster()
        async with b.subscribe():
            pass
        return b.subscriber_count  # discarded on context exit → no leak

    assert asyncio.run(scenario()) == 0


def test_publish_fans_out_to_all_subscribers():
    async def scenario() -> list[str]:
        b = Broadcaster()
        async with b.subscribe() as q1, b.subscribe() as q2:
            assert b.subscriber_count == 2
            await b.publish("x")
            return [await q1.get(), await q2.get()]

    assert asyncio.run(scenario()) == ["x", "x"]


def test_publish_drops_for_a_full_queue_without_raising():
    # A slow consumer whose queue is full must not back-pressure publish or
    # other clients — the message is silently dropped for that consumer only.
    async def scenario() -> int:
        b = Broadcaster(max_queue=1)
        async with b.subscribe() as q:
            await b.publish("first")  # fills the maxsize-1 queue
            await b.publish("second")  # QueueFull → dropped, no exception
            assert q.qsize() == 1
            return q.get_nowait() == "first"

    assert asyncio.run(scenario()) is True


def test_publish_with_no_subscribers_is_a_noop():
    async def scenario() -> None:
        await Broadcaster().publish("into the void")  # must not raise

    asyncio.run(scenario())
