# Signal incident response

Signal groups HTTP request logs into minute windows and highlights unusual traffic for review. It does not infer root causes or run remediation.

## Try Phase 2

For an existing Phase 1 checkout, run `backend/.venv/Scripts/python -m pip install -r backend/requirements.lock` before restarting below. The migration keeps existing reports.

1. Add or select a service in Overview.
2. Download the [synthetic sample](frontend/public/sample.csv) and choose it under Analyze request logs.
3. Click Analyze. The sample has spikes at 10:14 and 10:15 UTC. Switch metrics or select a bar to inspect the minute.
4. Reopen saved analyses from Incidents. Only aggregates, scores and flags are persisted.

POST /api/v1/incidents accepts multipart fields `service_id` and `file`. Use UTF-8 up to 2 MiB and 10–1,440 distinct minutes. Each row is one request. Use CSV headers `timestamp,status,latency_ms` or LOG/TXT lines like `2026-12-24T10:00:00Z 200 120 optional message`. Use ISO timestamps without spaces. Missing time zones mean UTC. Blank lines and extra message fields are ignored. Invalid records reject the upload.

Each observed UTC minute contributes request count, 5xx percentage and nearest-rank p95 latency. Missing minutes are omitted. Isolation Forest fits the current upload, so most minutes should be normal. A negative decision score triggers review only if volume differs by at least 50%, errors rise by at least 5 percentage points, or latency doubles and increases by at least 50 ms relative to the file medians. A score is not a probability. This approach can miss sustained failures and gaps in traffic.

## Restart on Windows

Use PowerShell in this folder with Docker Desktop running. The prepared workspace already has backend/.env, the virtual environment and frontend dependencies. For a fresh checkout, first run the setup below.

```powershell
docker compose --env-file backend/.env up -d --wait db
Set-Location backend
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal at the repository root run `npm.cmd --prefix frontend run dev`. Open http://127.0.0.1:5173 and add a service such as payments-api. Refresh to confirm persistence. FastAPI exposes interactive docs at http://127.0.0.1:8000/docs. Vite proxies /api to FastAPI. Keep these unauthenticated development servers on loopback.

Stop terminal servers with Ctrl+C. Stop the database with `docker compose --env-file backend/.env stop db` from the root. The signal_data volume persists. Preserve the generated password across restarts.

## Fresh checkout only

Use Python 3.13, Node 24 and Docker Compose with Linux containers.

```powershell
py -3.13 -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -r backend/requirements.lock
python -c "import secrets; open('backend/.env','x').write('SIGNAL_PASSWORD='+secrets.token_hex(24))"
npm.cmd --prefix frontend ci
```

Only backend/.env supplies the local database password. Do not commit credentials. PostgreSQL 17 listens on 127.0.0.1:55432. Migration 001 enables vector and defines services, incidents and document_chunks with 384-dimensional embeddings.

## Verification

Run these from the root with the database running and migrated.

```powershell
npm.cmd --prefix frontend run build
Set-Location backend
.venv/Scripts/python -m alembic check
.venv/Scripts/python -m pytest -q
```

The test uses a transaction and rolls back its records. The API supports GET /api/v1/health, GET and POST /api/v1/services, GET /api/v1/incidents and GET /api/v1/incidents/{id}. The static Signal.html wireframe is separate from the live application.
