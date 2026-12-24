from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.analysis import aggregate, analyze
from app.db import engine, session
from app.main import app

SAMPLE = (Path(__file__).parents[1] / "frontend/public/sample.csv").read_bytes()
NORMAL = "".join(f"2026-12-24T10:{i:02}:00Z 200 90 secret=test\n"
                 for i in range(20)).encode()


def test_normal_log():
    result = analyze("access.log", NORMAL)
    assert not any(w["flagged"] for w in result)
    assert "secret" not in str(result)


def test_timezone_grouping_and_sorting():
    data = NORMAL + b"2026-12-24T11:00:59+01:00 503 400\n"
    first = aggregate("access.txt", data)[0]
    assert first == {"minute": "2026-12-24T10:00:00+00:00",
                     "requests": 2, "error_pct": 50, "p95_ms": 400}


def test_spikes():
    results = analyze("sample.csv", SAMPLE)
    assert [w["minute"][11:16] for w in results if w["flagged"]] == ["10:14", "10:15"]


@pytest.mark.parametrize("name,data", [
    ("bad.exe", NORMAL), ("bad.log", b"\xff"), ("bad.csv", b"wrong,columns"),
    ("short.txt", b""), ("bad.log", NORMAL + b"bad time 200"),
    ("bad.log", NORMAL + b"2026-12-24T10:00Z 600 1"),
    ("bad.log", NORMAL + b"2026-12-24T10:00Z 200 nan"),
])
def test_invalid(name, data):
    with pytest.raises(ValueError):
        analyze(name, data)


def test_upload_and_reopen():
    with engine.connect() as connection, connection.begin() as transaction:
        with Session(connection, join_transaction_mode="create_savepoint") as db:
            app.dependency_overrides[session] = lambda: db
            try:
                client = TestClient(app)
                url = "/api/v1/incidents"
                service = client.post("/api/v1/services", json={"name":"demo-" + uuid4().hex})
                key = service.json()["id"]

                def send(content, service_id=key):
                    return client.post(url, data={"service_id":service_id},
                                       files={"file":("sample.csv", content)})

                assert send(SAMPLE, -1).status_code == 404
                assert send(b"bad").status_code == 422
                assert send(b"x" * (2**21 + 1)).status_code == 413
                response = send(SAMPLE)
                assert response.status_code == 201
                report = response.json()
                assert report["status"] == "Review"
                db.expire_all()
                assert client.get(f"{url}/{report['id']}").json() == report
                assert "windows" not in client.get(url).json()[0]
            finally:
                app.dependency_overrides.clear()
        transaction.rollback()
