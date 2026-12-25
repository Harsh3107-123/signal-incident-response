import json
import logging
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, Query, UploadFile, Form
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import select, text, func
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError
from sqlalchemy.orm import Session, load_only

from . import knowledge
from .analysis import analyze
from .benchmark import OUTPUT
from .db import session
from .models import Service, Incident
from .workflow import SCENARIOS, supported, workflow

app = FastAPI(title="Signal", version="0.6.0")

# Docker serves the built Vue app. Development still uses Vite.
web = Path(__file__).resolve().parents[1] / "web"
if web.is_dir():
    app.mount("/assets", StaticFiles(directory=web / "assets"))

    @app.get("/", include_in_schema=False)
    @app.get("/incidents", include_in_schema=False)
    @app.get("/services", include_in_schema=False)
    @app.get("/evaluation", include_in_schema=False)
    def dashboard():
        return FileResponse(web / "index.html")

    @app.get("/sample.csv", include_in_schema=False)
    def sample():
        return FileResponse(web / "sample.csv")

@app.exception_handler(OperationalError)
@app.exception_handler(ProgrammingError)
def database_error(request, exc):
    return JSONResponse({"detail": "Check PostgreSQL and run the database migrations."}, status_code=503)

class Name(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")

class Registered(Name):
    id: int
    created_at: datetime

class Report(BaseModel):
    id: int
    service_id: int
    summary: str
    status: str
    created_at: datetime

@app.get("/api/v1/health")
def health(db: Session = Depends(session)):
    version = db.scalar(text("SELECT extversion FROM pg_extension WHERE extname='vector'"))
    if not version or not db.scalar(text("SELECT to_regclass('services') IS NOT NULL")):
        raise HTTPException(503, "Run database migrations.")
    return {"status": "ready", "pgvector": version}

@app.get("/api/v1/services", response_model=list[Registered])
def services(db: Session = Depends(session)):
    return db.scalars(select(Service).order_by(Service.name)).all()

@app.post("/api/v1/services", response_model=Registered, status_code=201)
def register(data: Name, db: Session = Depends(session)):
    service = Service(name=data.name)
    db.add(service)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if exc.orig.sqlstate == "23505":
            raise HTTPException(409, "Service already registered.") from exc
        raise
    db.refresh(service)
    return service

@app.get("/api/v1/incidents", response_model=list[Report])
def incidents(limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
              service_id: int | None = None, status: str | None = None,
              db: Session = Depends(session)):
    query = select(Incident).options(load_only(
        Incident.id, Incident.service_id, Incident.summary, Incident.status, Incident.created_at
    ))
    if service_id is not None:
        query = query.where(Incident.service_id == service_id)
    if status:
        query = query.where(Incident.status == status)
    return db.scalars(query.order_by(Incident.id.desc()).limit(limit).offset(offset)).all()


@app.get("/api/v1/analytics")
def analytics(db: Session = Depends(session)):
    # Count all reports, independently of the history page and its filters.
    query = (select(Service.name, Incident.status, func.count())
             .join(Incident, Incident.service_id == Service.id)
             .group_by(Service.name, Incident.status).order_by(Service.name))
    statuses = {}
    services = {}
    for name, status, count in db.execute(query):
        statuses[status] = statuses.get(status, 0) + count
        services[name] = services.get(name, 0) + count
    return {"total": sum(statuses.values()), "statuses": statuses, "services": services}


@app.get("/api/v1/benchmark")
def benchmark():
    if not OUTPUT.exists():
        return None
    return json.loads(OUTPUT.read_text(encoding="utf-8"))

class Analysis(Report):
    windows: list[dict] | None
    diagnosis: dict | None


@app.post("/api/v1/incidents", response_model=Analysis, status_code=201)
def upload(file: UploadFile, service_id: int = Form(), db: Session = Depends(session)):
    if not file or not file.filename:
        raise HTTPException(400, "Choose a log file.")
    if not db.get(Service, service_id):
        raise HTTPException(404, "Service not found.")
    limit = 2 * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "Choose a file up to 2 MiB.")
    try:
        windows = analyze(file.filename, data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    count = sum(w["flagged"] for w in windows)
    report = Incident(service_id=service_id, windows=windows,
                      status="Review" if count else "Normal",
                      summary=f"{count} of {len(windows)} observed minutes flagged")
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


@app.get("/api/v1/incidents/{incident_id}", response_model=Analysis)
def incident(incident_id: int, db: Session = Depends(session)):
    result = db.get(Incident, incident_id)
    if not result:
        raise HTTPException(404, "Incident not found.")
    return result


@app.get("/api/v1/knowledge")
def search_runbooks(q: str = Query(min_length=3, max_length=300), db: Session = Depends(session)):
    try:
        return knowledge.search(db, q)
    except OSError as exc:
        raise HTTPException(503, "Download the local embedding model first.") from exc


def lock_report(db, incident_id):
    # Concurrent clicks must see the first committed decision before proceeding.
    report = db.get(Incident, incident_id, with_for_update=True, populate_existing=True)
    if not report:
        raise HTTPException(404, "Incident not found.")
    return report


def save_result(db, report, state):
    report.status = state["status"]
    report.diagnosis = state["result"]
    db.commit()
    return state["result"]


@app.post("/api/v1/incidents/{incident_id}/diagnosis")
def create_diagnosis(incident_id: int, db: Session = Depends(session)):
    report = lock_report(db, incident_id)
    if report.diagnosis and report.diagnosis.get("review"):
        return report.diagnosis
    try:
        saved = report.diagnosis or {}
        state = workflow.invoke({"db": db, "windows": report.windows or [],
                                 "result": saved if saved.get("status") == "hypothesis" else {}})
    except OSError as exc:
        logging.exception("Local diagnosis failed")
        raise HTTPException(503, "Local model unavailable. Check the model setup in README.") from exc
    return save_result(db, report, state)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    proposal_id: str = Field(min_length=1, max_length=64)
    approved: StrictBool
    comment: str = Field(default="", max_length=500)


@app.post("/api/v1/incidents/{incident_id}/decision")
def decide(incident_id: int, decision: Decision, db: Session = Depends(session)):
    if not decision.approved and not decision.comment:
        raise HTTPException(422, "Enter a reason for rejecting the proposal.")
    report = lock_report(db, incident_id)
    result = report.diagnosis or {}
    review = result.get("review", {})
    if (report.status != "Awaiting approval" or review.get("status") != report.status
            or review.get("id") != decision.proposal_id):
        raise HTTPException(409, "Proposal no longer pending. Reopen the report.")
    if not supported(result) or review["action"] != SCENARIOS[result["title"]][0]:
        raise HTTPException(409, "The proposal no longer matches the supported actions.")
    state = workflow.invoke({"result": result, "approved": decision.approved,
                             "comment": decision.comment})
    return save_result(db, report, state)
