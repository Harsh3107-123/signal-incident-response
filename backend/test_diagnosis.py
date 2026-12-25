from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import diagnosis, knowledge
from app.db import engine, session
from app.main import app

WINDOW = {"minute": "2026-12-24T10:15:00+00:00", "requests": 12,
          "error_pct": 75, "p95_ms": 1800, "flagged": True,
          "reasons": ["5xx rate rose at least 5 percentage points",
                      "P95 at least doubled and rose by 50 ms or more"]}


def test_no_evidence(monkeypatch):
    assert diagnosis.diagnose(None, [])["status"] == "normal"
    monkeypatch.setattr(diagnosis, "search", lambda *_: [{"similarity": 0.1}])
    assert diagnosis.diagnose(None, [WINDOW])["status"] == "insufficient"


def test_local_rag():
    # Exercise real models, pgvector, citations and reopening a saved report.
    with engine.connect() as connection, connection.begin() as transaction:
        with Session(connection, join_transaction_mode="create_savepoint") as db:
            app.dependency_overrides[session] = lambda: db
            try:
                client = TestClient(app)
                count = knowledge.index_books(db)
                assert count == len(knowledge.read_sections(knowledge.BOOKS))
                matches = client.get("/api/v1/knowledge", params={"q":"database connection wait times"}).json()
                assert len(matches) == 3
                assert any("Database contention" in p["excerpt"] for p in matches)

                service = client.post("/api/v1/services", json={"name": "rag-" + uuid4().hex}).json()
                sample = Path(__file__).parents[1] / "frontend/public/sample.csv"
                upload = client.post("/api/v1/incidents", data={"service_id": service["id"]},
                                     files={"file": ("sample.csv", sample.read_bytes())})
                assert upload.status_code == 201
                url = f"/api/v1/incidents/{upload.json()['id']}"
                response = client.post(url + "/diagnosis")
                assert response.status_code == 200, response.text
                result = response.json()
                assert result["status"] == "hypothesis", result
                assert result["review"]["status"] == "Awaiting approval"
                quote = result["sources"][result["citation"] - 1]["excerpt"]
                assert quote.splitlines() == [result["title"], result["hypothesis"], result["check"]]
                db.expire_all()
                assert client.get(url).json()["diagnosis"] == result
                assert client.post(url + "/diagnosis").json() == result
                before = client.get("/api/v1/analytics").json()["statuses"]
                decision = {"approved": True, "proposal_id": result["review"]["id"]}
                assert client.post(url + "/decision", json=decision).status_code == 200
                after = client.get("/api/v1/analytics").json()["statuses"]
                assert after.get("Awaiting approval", 0) == before["Awaiting approval"] - 1
                assert after["Simulated"] == before.get("Simulated", 0) + 1
                assert client.get(url).json()["status"] == "Simulated"
            finally:
                app.dependency_overrides.clear()
        transaction.rollback()
