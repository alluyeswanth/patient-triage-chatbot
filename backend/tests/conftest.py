"""Shared pytest fixtures.

Environment is set BEFORE the app is imported so tests use a temporary
SQLite file and never call OpenAI (even if your real .env has a key).
"""
import os
import sys
import tempfile
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

_TMP_DIR = tempfile.mkdtemp(prefix="triage_tests_")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DIR}/test.db"
os.environ["LLM_ENABLED"] = "false"
os.environ["OPENAI_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import database  # noqa: E402
import models  # noqa: E402,F401
from main import app  # noqa: E402


@pytest.fixture()
def fresh_db():
    """Empty tables + sample specialists before each test."""
    database.Base.metadata.drop_all(database.engine)
    database.init_db()
    yield


@pytest.fixture()
def db(fresh_db):
    session = database.SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(fresh_db):
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def patient(**overrides) -> dict:
    data = {
        "patient_id": "P001", "age": 35, "gender": "female",
        "symptoms": "mild fever and runny nose", "days_suffering": 2,
        "existing_conditions": "",
    }
    data.update(overrides)
    return data
