"""FastAPI application entrypoint.

Thin: it wires CORS, routers, and a lifespan that creates tables and (outside
tests) launches the background call simulator. All logic lives in services/.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import calls, campaigns, metrics, stream
from app.core.config import settings
from app.core.database import create_all
from app.data.simulator import run_simulator


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Ensure schema exists. In a real system this is Alembic; create_all is fine
    # for a file-based demo DB (see CLAUDE.md §16 — migrations are out of scope).
    create_all()

    sim_task: asyncio.Task[None] | None = None
    if settings.enable_simulator:
        # The simulator stands in for a real ingestion pipeline (Kafka → processor).
        sim_task = asyncio.create_task(run_simulator())

    try:
        yield
    finally:
        if sim_task is not None:
            sim_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sim_task


app = FastAPI(title="Call Analytics Dashboard API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(campaigns.router)
app.include_router(calls.router)
app.include_router(metrics.router)
app.include_router(stream.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
