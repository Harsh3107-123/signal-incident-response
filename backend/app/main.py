from datetime import datetime
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError
from sqlalchemy.orm import Session
from .db import session
from .models import Service, Incident

app = FastAPI(title="Signal", version="0.1.0")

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
              db: Session = Depends(session)):
    return db.scalars(select(Incident).order_by(Incident.id.desc()).limit(limit).offset(offset)).all()

@app.get("/api/v1/incidents/{incident_id}", response_model=Report)
def incident(incident_id: int, db: Session = Depends(session)):
    result = db.get(Incident, incident_id)
    if not result:
        raise HTTPException(404, "Incident not found.")
    return result
