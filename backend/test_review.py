from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import engine, session
from app.main import app
from app.models import Incident, Service
from app.workflow import supported


@pytest.fixture
def case():
    with engine.connect() as conn, conn.begin() as transaction:
        with Session(conn, join_transaction_mode="create_savepoint") as db:
            service = Service(name="review-" + uuid4().hex)
            db.add(service)
            db.flush()
            # A saved Phase 3 diagnosis should work without rerunning the LLM.
            result = {"status": "hypothesis", "title": "Slow queries",
                      "hypothesis": "Possible slow query", "check": "Inspect traces",
                      "citation": 1, "sources": [{"excerpt": "Slow queries\nPossible slow query\nInspect traces"}]}
            report = Incident(service_id=service.id, summary="Spike", status="Review", diagnosis=result)
            db.add(report)
            db.flush()
            app.dependency_overrides[session] = lambda: db
            try:
                yield TestClient(app), f"/api/v1/incidents/{report.id}", db, report
            finally:
                app.dependency_overrides.clear()
        transaction.rollback()


@pytest.mark.parametrize("approved", [True, False])
def test_review(case, approved):
    client, url, db, report = case
    proposal = client.post(url + "/diagnosis").json()["review"]
    assert proposal["status"] == "Awaiting approval"
    assert "outcome" not in proposal
    db.expire_all()
    assert client.get(url).json()["diagnosis"]["review"] == proposal
    body = {"approved": approved, "proposal_id": proposal["id"], "comment": "Reviewed"}
    endpoint = url + "/decision"
    assert client.post(endpoint, json={**body, "proposal_id": "old"}).status_code == 409
    assert client.post(endpoint, json={**body, "action": "custom"}).status_code == 422
    assert client.post(endpoint, json={**body, "approved": False, "comment": " "}).status_code == 422
    response = client.post(endpoint, json=body)
    assert response.status_code == 200
    review = response.json()["review"]
    assert review["status"] == ("Simulated" if approved else "Rejected")
    assert bool(review["outcome"]) == approved
    assert review["comment"] == "Reviewed"
    assert client.post(endpoint, json=body).status_code == 409
    db.expire_all()
    assert client.get(url).json()["status"] == review["status"]
    assert client.post(url + "/diagnosis").json()["review"] == review


def test_invalid_citation(case):
    client, url, db, report = case
    assert not supported({**report.diagnosis, "title": "Unknown action"})
    report.diagnosis = {**report.diagnosis, "citation": 9}
    db.flush()
    assert "review" not in client.post(url + "/diagnosis").json()
    assert client.get(url).json()["status"] == "Needs investigation"
    assert client.post(url + "/decision", json={"proposal_id":"x", "approved":True}).status_code == 409


def test_normal(case):
    client, url, db, report = case
    report.diagnosis = None
    db.flush()
    assert client.post(url + "/diagnosis").json()["status"] == "normal"
    assert client.get(url).json()["status"] == "Normal"
