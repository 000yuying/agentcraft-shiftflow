import os
import json
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app
from app.database import engine

client = TestClient(app)

def test_liveness_matches_contract():
    spec = json.loads(Path("contracts/openapi.json").read_text())
    assert "200" in spec["paths"]["/health"]["get"]["responses"]
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_postgresql_migration_and_transaction():
    with engine().begin() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0001"
    with engine().connect() as connection:
        transaction = connection.begin()
        row = connection.execute(text("INSERT INTO schedule_runs (status) VALUES ('draft') RETURNING id")).scalar_one()
        transaction.rollback()
        assert connection.execute(text("SELECT count(*) FROM schedule_runs WHERE id=:id"), {"id": row}).scalar_one() == 0
    assert client.get("/ready").json() == {"status": "ok"}

def test_database_unavailable_is_503_without_private_details(monkeypatch):
    original = os.environ["DATABASE_URL"]
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://invalid@127.0.0.1:1/invalid")
    engine.cache_clear()
    try:
        response = client.get("/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "unavailable"}
        assert original not in response.text
    finally:
        engine.cache_clear()
