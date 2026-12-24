from uuid import uuid4
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.db import engine, session
from app.main import app
from app.models import Incident, Chunk

def test_foundation():
    with engine.connect() as conn, conn.begin() as transaction:
        with Session(conn, join_transaction_mode="create_savepoint") as db:
            app.dependency_overrides[session] = lambda: db
            try:
                client = TestClient(app, base_url="http://testserver/api/v1/")
                assert client.get("health").json()["pgvector"]
                data = {"name": "test-" + uuid4().hex}
                result = client.post("services", json=data)
                assert result.status_code == 201
                key = result.json()["id"]
                assert result.json() in client.get("services").json()
                assert client.post("services", json=data).status_code == 409
                assert client.post("services", json={"name":" "}).status_code == 422
                obj = Incident(service_id=key, summary="example", status="pending")
                db.add_all([obj, Chunk(source="test", content="sample", embedding=[1.0]*384)])
                db.flush()
                assert client.get("incidents").json()[0]["id"] == obj.id
                assert client.get(f"incidents/{obj.id}").json()["summary"] == "example"
                assert client.get("incidents/-1").status_code == 404
                assert db.scalar(text("select '[1,0]'::vector <=> '[0,1]'::vector")) == 1
            finally:
                app.dependency_overrides.clear()
        transaction.rollback()
