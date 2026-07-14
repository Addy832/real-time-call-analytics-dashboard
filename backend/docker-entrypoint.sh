#!/bin/sh
# Container entrypoint: optionally seed the DB, then hand off to the CMD.
#
# Seeding is idempotent and reproducible (fixed RNG seed, CLAUDE.md §9): it wipes
# and rebuilds the historical calls so the demo always looks the same. Disable it
# with APP_SEED_ON_START=false to keep whatever the simulator has accumulated
# across restarts.
set -e

if [ "${APP_SEED_ON_START:-true}" = "true" ]; then
  echo "[entrypoint] Seeding database at ${APP_DATABASE_URL} ..."
  python -m app.data.seed
fi

# exec so uvicorn becomes PID 1 and receives SIGTERM directly (graceful shutdown).
exec "$@"
