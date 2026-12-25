from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import main
from app.benchmark import CASES, sample, summarize
from app.db import engine, session
from app.models import Incident, Service


def test_benchmark_labels_and_metrics():
    assert len(CASES) * 4 == 24
    assert len({sample(case, variant) for case in CASES for variant in range(4)}) == 24
    rows = [
        dict(expected="A", target=10, flagged=[10], selected="B", retrieved=["A","B"], cited=True, seconds=1),
        dict(expected="B", target=11, flagged=[], selected=None, retrieved=[], cited=False, seconds=4),
        dict(expected=None, target=None, flagged=[12], selected=None, retrieved=[], cited=False, seconds=2),
    ]
    assert summarize(rows) == {
        "cases":3, "incidents":2, "controls":1, "false_alarms":1, "f1":0.5,
        "retrieval_hits":1, "correct":0, "predictions":1, "citations":1, "median":2, "p95":4
    }


def test_benchmark_api(tmp_path, monkeypatch):
    path = tmp_path / "benchmark.json"
    monkeypatch.setattr(main, "OUTPUT", path)
    client = TestClient(main.app)
    assert client.get("/api/v1/benchmark").json() is None
    path.write_text('{"rows":[]}', encoding="utf-8")
    assert client.get("/api/v1/benchmark").json() == {"rows":[]}


def test_analytics_and_history():
    with engine.connect() as conn, conn.begin() as transaction:
        with Session(conn, join_transaction_mode="create_savepoint") as db:
            main.app.dependency_overrides[session] = lambda: db
            try:
                client = TestClient(main.app)
                before = client.get("/api/v1/analytics").json()
                service = Service(name="analytics-" + uuid4().hex)
                db.add(service)
                db.flush()
                for i in range(55):
                    db.add(Incident(service_id=service.id, summary=str(i),
                                    status="Normal" if i < 54 else "Review"))
                db.flush()
                after = client.get("/api/v1/analytics").json()
                assert after["total"] == before["total"] + 55
                assert after["services"][service.name] == 55
                assert after["statuses"]["Normal"] == before["statuses"].get("Normal", 0) + 54
                url = f"/api/v1/incidents?service_id={service.id}"
                assert len(client.get(url).json()) == 50
                assert len(client.get(url + "&offset=50").json()) == 5
                assert len(client.get(url + "&status=Review").json()) == 1
                assert client.get(url + "&status=Simulated").json() == []
            finally:
                main.app.dependency_overrides.clear()
        transaction.rollback()
