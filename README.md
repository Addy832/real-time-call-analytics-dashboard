# Real-Time Call Analytics Dashboard

A real-time dashboard that shows a marketing manager how inbound calls are performing:
**which campaigns generate calls and conversions, while keeping missed calls visible for
follow-up.** Every feature ladders up to that one decision.

- **Backend:** FastAPI + SQLAlchemy 2.0 + SQLite, Server-Sent Events for real-time.
- **Frontend:** React + Vite + TypeScript (strict) + TanStack Query + Recharts.

---

## Quick start

Recommended: Docker Compose

Requirements:

- Docker Desktop
- Docker Compose v2

From the project root, run:

```bash
docker compose up --build
```

Open the dashboard at **http://localhost:3000** and the API docs at **http://localhost:8000/docs**.
To stop the stack later, run:

```bash
docker compose down
```

If you prefer to run the services locally instead of in containers, use the backend/frontend sections below.

### Backend (`backend/`)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # or: uv venv .venv && source .venv/bin/activate
pip install -e ".[dev]"                              # or: uv pip install -e ".[dev]"
python -m app.data.seed                             # seed ~15 days of history (reproducible)
uvicorn app.main:app --reload --port 8000           # API at http://localhost:8000, docs at /docs
pytest                                               # 22 tests
ruff check . && ruff format .
```

On startup the app also launches a background **simulator** that writes a new call every
few seconds and pushes it over SSE — that's the "real-time" you'll see in the feed.

### Frontend (`frontend/`)

```bash
cd frontend
npm install
cp .env.example .env        # VITE_API_URL=http://localhost:8000
npm run dev                 # http://localhost:5173
npm run build               # typecheck (strict) + production build
npm run test                # vitest
npm run lint
```

Open **http://localhost:5173**. Watch the live feed prepend new calls and the KPIs/charts
refresh on their own.

## Key trade-offs & decisions

### 1. `status` and `outcome` are separate dimensions (the most important modeling call)
The brief lists "connected / missed / converted" as one set of statuses, but those conflate
two independent questions. I modeled them separately:

- `status`: `CONNECTED | MISSED` — *was the call answered?*
- `outcome`: `CONVERTED | NOT_CONVERTED` — *did it produce a business result?*

The UI's single "display status" (`missed` / `connected` / `converted`) is **derived** from
those two in exactly one place ([`services/conversion.py`](backend/app/services/conversion.py)).
Collapsing them into one enum would block the obvious next features — callback tracking,
unresolved states, delayed/attributed conversions. This is the difference between a design
decision and "the first thing that worked."

### 2. Conversion rate = conversions / **total** calls (not / connected calls)
A missed call is a lost opportunity, so it *should* drag the rate down — that's the number a
marketing manager acts on. The alternative denominator (`/ connected`, "of the calls we
answered, how many converted") is a call-centre efficiency metric; I noted it in the code as
a one-line addition if the product ever wants both. Divide-by-zero is guarded (0 calls → 0.0).

### 3. Real-time via SSE, not WebSockets or polling
The dashboard is **server → client only**. SSE is exactly that: plain HTTP, native
`EventSource` with automatic reconnect, no protocol upgrade or extra library. WebSockets'
bidirectionality would be unused complexity; polling wastes requests and adds latency.
The client prepends the streamed call to the feed instantly and **debounces** an
invalidation of the aggregate queries so a burst of calls triggers one refetch, not N.

### 4. SQLite + a repository layer
Zero-setup and perfect for a demo. Because **all DB access is isolated in `repositories/`**,
moving to Postgres is a one-area change, not a scavenger hunt. Aggregations (volume buckets,
conversion grouping, summary) are done **in SQL** (`strftime` bucketing, conditional
`SUM(CASE …)`), not by pulling rows into Python — the honest, scalable pattern. The SQLite
`strftime` is the one place that becomes `date_trunc` on Postgres.

### 5. On-the-fly aggregation vs pre-computed rollups
I aggregate per-request against the raw `calls` table. For this data size it's simple and
correct, and `calls(started_at)` / `calls(campaign_id)` are indexed. At scale this is the
third thing to break (see below) → pre-aggregated rollups / materialized views.

### 6. In-memory broadcaster
A singleton of `asyncio.Queue`s with context-managed subscribe/cleanup. It's **per-process**,
so it does not fan out across replicas — a deliberate MVP choice and the *first* thing I'd
change at scale. It lives behind a tiny `publish`/`subscribe` interface so swapping in Redis
Pub/Sub is localized to one file.

### 7. Previous-period comparison (the bonus)
`/api/metrics/summary` computes the same-length window immediately prior and returns deltas.
Volume/conversions are shown as signed **percentages**; rates as absolute **point** deltas
(a 24%→25% move is `+1.0pp`, not a percentage-of-a-percentage). No baseline (previous = 0)
renders as `—` rather than a fake `+100%`/∞. This is why the seeder generates ~15 days, not 7.

---

## What I'd do differently with more time

The biggest next steps are the ones that move this from a strong demo to a production-ready
analytics platform:

- **Move from SQLite to PostgreSQL in production** — stronger concurrency, better indexing
  options, and a clearer path to scaling the API and database layer.
- **Replace the in-process broadcaster with a shared event broker** — Redis Pub/Sub, NATS,
  or Kafka would let SSE updates fan out across multiple backend workers.
- **Add authentication, RBAC, and multi-tenant isolation** — protect analytics by account,
  role, and customer boundary instead of exposing the same view to everyone.
- **Add structured logging, metrics, and tracing** — request IDs, JSON logs, SSE and
  simulator metrics, DB timings, and distributed tracing would make operations far easier.
- **Introduce retention, archival, and partitioning** — define how long call data is kept,
  where older records are archived, and how the tables are partitioned over time.
- **Replace the simulator with real ingestion and idempotency controls** — webhooks or an
  event consumer from a telephony provider, with duplicate-event protection for retries.
- **Add pre-aggregated rollups and caching** — keep dashboard queries fast over longer
  windows as the dataset grows.
- **Improve the UX for resilience and scale** — clearer loading, empty, partial-failure,
  and reconnecting states, plus better pagination and export/reporting support.
- **Add CI/CD, security hardening, and operational safeguards** — automated quality gates,
  secrets management, container security, backups, and load testing would be the next
  major maturity step.
- **Expand the analytics surface** — a timeseries endpoint for conversion trend over time,
  better SSE heartbeat/reconnect behavior, and a richer historical-data experience would
  make the product more useful to managers.

Auth/RBAC, real telephony ingestion, multi-tenancy, in-progress/partial call states,
delayed/attributed conversions, callback tracking, alerting, data export, CI/CD,
containerization. All are noted as future work in code comments; none are needed to
demonstrate the core product decision, and building them would trade away clarity for
surface area. See the scaling story below for where tenancy and ingestion re-enter.

## Honesty note

The code here reflects choices I can explain and defend end-to-end — the domain model,
the conversion definition, the SSE design, and the layering are the parts I'd most want to
talk through. I used AI assistance to move quickly on boilerplate (config, chart wiring,
CSS), but nothing in the architecture or the domain rules is a black box to me.

---

## Scaling story — "if this served 500 enterprise customers, what breaks first?"

In order:

1. **In-memory SSE broadcaster** is per-process → doesn't fan out across replicas.
   → Redis Pub/Sub (or a broker) behind the broadcaster interface; a dedicated push tier;
   sticky sessions or coalesced updates.
2. **SQLite** is single-writer/file-based. → Postgres with pooling (PgBouncer); read replicas
   for this read-heavy dashboard.
3. **On-request aggregation over raw `calls`** gets expensive. → pre-aggregated rollup tables /
   materialized views / a time-series store (e.g. TimescaleDB continuous aggregates); cache
   hot windows in Redis.
4. **No tenancy isolation.** → `tenant_id` on every row enforced in the repository layer (or
   Postgres RLS); partition/shard by tenant; per-tenant rate limits.
5. **Thousands of open SSE connections per node** → connection ceiling. → purpose-built
   fan-out service; horizontal scale behind an LB; batch/coalesce events.
6. **The simulator is a stand-in for ingestion.** Real system: event stream (Kafka) → stream
   processor → split OLTP (recent calls) and OLAP (analytics) stores; the dashboard reads the
   OLAP side.

The point: the layered structure makes each of these a **localized swap**, not a rewrite.

---

## API reference (base `/api`)

Shared list filters: `start`, `end` (ISO, default trailing 7 days), `campaign_id`,
`call_status` (display status: `connected|missed|converted`).

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/campaigns` | Campaigns for the filter dropdown |
| GET | `/api/calls` | Cursor-paginated recent calls, newest first (`limit`, `cursor`) |
| GET | `/api/metrics/volume` | Time buckets (`granularity=hourly\|daily`) |
| GET | `/api/metrics/conversion` | Grouped conversion metrics (`group_by=source\|campaign`) |
| GET | `/api/metrics/summary` | KPIs for the window + previous window + deltas |
| GET | `/api/stream` | SSE — emits `event: call` per new call |
| GET | `/health` | `{ "status": "ok" }` |

Interactive docs at **http://localhost:8000/docs**.
