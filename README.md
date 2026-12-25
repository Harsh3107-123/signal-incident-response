# Signal | AI incident response

Upload a request log, inspect anomalous minutes, compare a possible cause with a cited runbook and approve or reject a simulation. All model inference runs locally. The simulator has no access to production services.

[Watch the synthetic demo](docs/signal-demo.webm) · [Try the sample CSV](frontend/public/sample.csv) · [Deployment guide](docs/deployment.md)

## Docker quick start

Use Docker Desktop with Linux containers and Compose v2. Run these PowerShell commands from the repository root. Keep your existing `backend/.env` if you already have one. The password must match the persistent database volume.

```powershell
if (!(Test-Path backend/.env)) {
    $password = [guid]::NewGuid().ToString('N')
    Set-Content -Encoding ascii backend/.env "SIGNAL_PASSWORD=$password"
}
New-Item -Force -ItemType Directory backend/models,backend/storage | Out-Null
docker compose --env-file backend/.env build app
docker compose --env-file backend/.env run --rm --no-deps -e HF_HUB_OFFLINE=0 app python -m app.download_models
docker compose --env-file backend/.env up -d --wait
```

Open [Signal](http://127.0.0.1:18080), [Evaluation](http://127.0.0.1:18080/evaluation) or the [API docs](http://127.0.0.1:18080/docs). The download is needed only on first setup or when replacing the model cache. Subsequent starts use the last command. Stop with `docker compose --env-file backend/.env stop`.

This is a **single-user localhost deployment**. It has no authentication. Keep the published ports on loopback. For native development use the Windows instructions further down.

## Architecture

Vue 3 and TypeScript build to static files served by FastAPI. SQLAlchemy connects to PostgreSQL 17 with pgvector. Isolation Forest detects unusual minutes. MiniLM retrieves runbook sections, TinyLlama selects a hypothesis and LangGraph routes the review. PostgreSQL preserves pending decisions and their outcomes across restarts.

## Measured limitations

The reference run on 20 synthetic incidents and four controls achieved 1.00 minute F1, 12/20 retrieval hits and 8/20 exact cause matches. First-passage selection also matched 8/20. All 16 returned hypotheses matched their cited text. Four cases had no hypothesis. Median time was 24.55 seconds and p95 was 32.855 seconds on the development machine. The cases are deliberately simple and several causes share symptoms. Treat suggestions as investigation leads, never confirmed diagnoses.

## Phase 5 · Analytics and evaluation

**Incidents** filters by service and status. Page through ten reports at a time. Open a report and expand **Flagged evidence** to inspect the exact minutes and metrics alongside the diagnosis. **Evaluation** counts every saved report, including normal analyses, separately from the synthetic benchmark.

After database and model setup, run this in PowerShell from the repository root. On memory-limited machines stop the API first and restart it after the benchmark.

```powershell
Set-Location backend
.venv/Scripts/python -m app.benchmark
```

Refresh Evaluation to load or download the latest complete run. The command uses the current runbook index. It does not create incidents or approve simulations. Output is local to `backend/storage/benchmark.json`. GET `/api/v1/benchmark` returns null before the first run. GET `/api/v1/analytics` returns workspace totals.

The benchmark generates 20 synthetic spikes and four normal controls. Each file has 20 observed minutes. Five scenarios vary traffic and spike timing four times each. The pipeline receives only the generated requests. The expected labels are used for scoring. These examples are regression checks, not an independent production dataset. Several causes can produce similar metrics.

- Minute F1 pools flagged minutes across files. A flag outside a labeled spike counts as a false positive.
- Retrieval measures the expected section title among up to three qualifying matches. The first-passage baseline and model are scored against all incident labels. Abstentions count as misses.
- Citation matching checks quoted text and action eligibility among returned hypotheses. It does not establish factual correctness.
- Median and nearest-rank p95 cover parsing through graph completion including cold start, excluding file generation, network and human review.

For frontend tests run `npm.cmd ci` then `npx.cmd playwright test` from frontend with Microsoft Edge installed. They use mocked API fixtures on port 5190. Run the backend tests below for PostgreSQL and real-model integration.

## Phase 4 · Review an incident

For a Phase 3 checkout, install the updated lock file and restart the API and Vue servers below. No database migration or model download is needed for this upgrade.

1. Analyze the sample and click **Investigate with AI**. For older saved hypotheses click **Check for a simulation**.
2. Review the evidence and suggested exercise. Normal traffic and insufficient or unsupported evidence cannot enter approval.
3. Choose **Approve simulation** and confirm, or enter a note and choose **Reject proposal**. Decisions are final. Upload the sample again to try the other path.
4. Reopen the report from Incidents to see the outcome, timestamp and note. Never enter secrets in a note.

The first LangGraph run investigates and checks the quoted runbook section against the fixed scenarios in `backend/app/workflow.py`. PostgreSQL stores the pending proposal in the existing diagnosis JSON. No worker stays open while you review. A second graph run records rejection or returns a predefined fictional outcome. It does not contact a service or confirm recovery.

POST `/api/v1/incidents/{id}/decision` accepts `proposal_id` from the saved review, a boolean `approved`, and a `comment` (required for rejection). A row lock prevents two decisions. Stale and duplicate requests return HTTP 409. This single-user local app has no user authentication.

## Try Phase 3

After setup, analyze the sample CSV and click **Investigate with AI**. The first request loads the models. Check the highlighted minute and expand the numbered runbook sources. Reopen the report from Incidents to see the saved result.

- MiniLM embeds the symptoms of one flagged minute. PostgreSQL ranks up to three passages by cosine similarity. The initial 0.35 cutoff is a heuristic, not a confidence score.
- TinyLlama runs on CPU. It scores the possible answer letters in a prompt containing the observation and retrieved sections. The winning section supplies both the possible cause and verification step verbatim. This constrained approach keeps the citations exact. Metrics alone cannot prove the root cause.
- No flagged minutes means no diagnosis. With no qualifying match, investigate manually. Reindexing leaves previously saved citations intact.
- Add reviewed Markdown files to `backend/knowledge`. Each section has three lines: a `## Title`, one hypothesis and one verification step. Keep sections under 600 characters and free of secrets. Run `.venv/Scripts/python -m app.knowledge` from backend to replace the Markdown index.
- API: GET `/api/v1/knowledge?q=slow%20queries` and POST `/api/v1/incidents/{id}/diagnosis`.

### First model setup or Phase 2 upgrade

From the repository root, after creating the virtual environment, install the updated dependencies. Download missing public model files once (about 2.3 GB). The API uses only the local cache, with no hosted inference or API key.

```powershell
backend/.venv/Scripts/python -m pip install -r backend/requirements.lock
backend/.venv/Scripts/python -c "from huggingface_hub import snapshot_download; [snapshot_download(name, allow_patterns=['*.json','model.safetensors','*.txt','tokenizer.model']) for name in ['sentence-transformers/all-MiniLM-L6-v2','TinyLlama/TinyLlama-1.1B-Chat-v1.0']]"
```

Then run the restart steps below, including indexing. The integration tests use the same model cache.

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
.venv/Scripts/python -m app.knowledge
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
