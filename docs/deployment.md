# Running Signal locally

## What starts

Compose builds Vue with Node 24 and copies only its production assets into the Python 3.13 image. The app runs as a non-root user. One Uvicorn process serves the UI and API at http://127.0.0.1:18080. PostgreSQL is reachable from the app at db:5432 and from local development tools at 127.0.0.1:55432.

On startup the app waits for PostgreSQL, migrates the schema, rebuilds the managed runbook index in one transaction, and starts the server. The first build downloads CPU PyTorch and the other Python packages. Budget several GB for images, model files and build caches. The two model checkpoints alone take about 2.3 GB. Model inference can take a minute on a CPU.

## Persistent data

| Location | Contents |
|---|---|
| Compose volume signal_data | Database, incident aggregates, evidence, reviews and embeddings |
| backend/models | Local Hugging Face cache for Docker |
| backend/storage | Latest benchmark, partial progress and optional demo fixture |
| backend/.env | Local database password |

Keep these out of Git. Preserve the volume and its password together. Do not use the Compose volume removal option unless you intend to erase the database. This app does not retain uploaded raw logs. Review notes and runbooks can still contain sensitive information.

## Verify a deployment

Run from the repository root after the README setup.

```powershell
docker compose --env-file backend/.env ps
python backend/check_deployment.py
Invoke-RestMethod http://127.0.0.1:18080/api/v1/health
Invoke-RestMethod 'http://127.0.0.1:18080/api/v1/knowledge?q=slow%20queries'
```

Check that both containers are healthy and the search returns ranked passages. Add a service, analyze the supplied sample, open the flagged minutes and click Investigate with AI. Approve or reject only the simulated action. Reopen the incident to verify the decision persists. Refresh /incidents directly to test client routing.

## Benchmark and restart

To avoid loading two copies of the models, stop the app while keeping PostgreSQL running. This command does not insert synthetic incidents into history.

```powershell
docker compose --env-file backend/.env stop app
docker compose --env-file backend/.env run --rm app python -m app.benchmark
docker compose --env-file backend/.env up -d --wait
```

Only a completed run replaces the dashboard report. Inspect backend/storage/benchmark-progress.jsonl during a long run. After a code update, rebuild with `docker compose --env-file backend/.env up -d --build --wait`.

## Troubleshooting

- Inspect recent errors with `docker compose --env-file backend/.env logs --tail 60 app`.
- Missing model files: rerun the one-time download in the README. The Docker cache is separate from a native Python installation.
- Database authentication errors: restore the password used when this volume was created. Editing the environment file does not change an existing PostgreSQL password.
- On native Linux, make the two bind-mounted directories writable by the image's signal user. If the machine runs low on memory, close other local inference processes.
- The server loads the language model on the first diagnosis. Health checks verify database and schema readiness, not model accuracy.

## Recreate the video

The silent WebM is a replay of synthetic API results with model wait time omitted. It displays the benchmark results from the recording machine. With the native backend dependencies, model cache, populated index and completed benchmark available, run the following in PowerShell. The capture transaction rolls back. Keep the Docker UI running at port 18080 for the replay. Install Edge first.

```powershell
Set-Location backend
.venv/Scripts/python demo.py
Set-Location ../frontend
npm.cmd ci
npx.cmd playwright install ffmpeg
node demo.mjs
```

The browser uses fixture responses for API calls and records only the demo page.
