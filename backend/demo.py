"""Capture a synthetic report for the demo without saving any incident records."""
import json
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db import engine, session
from app.main import app


def capture(client):
    sample = Path("../frontend/public/sample.csv").read_bytes()
    service = client.post("/api/v1/services", json={"name": "demo-" + uuid4().hex}).raise_for_status()
    upload = client.post("/api/v1/incidents", data={"service_id": service.json()["id"]},
                         files={"file": ("sample.csv", sample)}).raise_for_status()
    url = f"/api/v1/incidents/{upload.json()['id']}"
    diagnosis = client.post(url + "/diagnosis").raise_for_status().json()
    body = {"approved": True, "proposal_id": diagnosis["review"]["id"]}
    decision = client.post(url + "/decision", json=body).raise_for_status().json()
    return {"report": upload.json(), "diagnosis": diagnosis, "decision": decision}


if __name__ == "__main__":
    with engine.connect() as conn, conn.begin() as transaction:
        with Session(conn, join_transaction_mode="create_savepoint") as db:
            app.dependency_overrides[session] = lambda: db
            fixture = capture(TestClient(app))
        transaction.rollback()
    Path("storage").mkdir(exist_ok=True)
    Path("storage/demo.json").write_text(json.dumps(fixture), encoding="utf-8")
    print("Captured synthetic diagnosis:", fixture["diagnosis"]["title"])
