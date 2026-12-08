"""Multiple doctor recommendations: lists, filtering, selection, booking, migration."""
import sqlite3
from collections import Counter
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine, select, update

import database
from dispatcher import DoctorDispatcher
from doctor_sources.excel_gp import ExcelGPService
from doctor_sources.sqlite_specialist import SQLiteSpecialistService
from models import Specialist
from schemas import AnalysisResult
from seed_data import SAMPLE_SPECIALISTS
from tests.conftest import patient


def chat(client, **kw):
    r = client.post("/api/chat", json=patient(**kw))
    assert r.status_code == 200
    return r.json()


# 1. Multiple GP doctors are returned (from Excel)
def test_multiple_gps_returned(client):
    body = chat(client, symptoms="mild fever")
    names = [d["name"] for d in body["doctors"]]
    assert len(names) == 7
    assert {"Dr. Ravi Kumar", "Dr. Priya Sharma", "Dr. Arjun Reddy", "Dr. Sneha Rao"} <= set(names)
    assert all(d["doctor_id"].startswith("GP") for d in body["doctors"])
    assert body["message"].startswith("We found 7 available General Physicians")


# 2. Multiple specialist doctors are returned (from SQLite)
@pytest.mark.parametrize("symptoms,specialty,minimum", [
    ("heart disease", "Cardiology", 5),
    ("cancer", "Oncology", 4),
    ("HIV", "Infectious Disease", 3),
    ("diabetes", "Endocrinology", 3),
    ("asthma", "Pulmonology", 3),
    ("arthritis", "Rheumatology", 3),
    ("itchy skin rash", "Dermatology", 3),
])
def test_multiple_specialists_returned(client, symptoms, specialty, minimum):
    body = chat(client, symptoms=symptoms)
    assert len(body["doctors"]) >= minimum
    # 3. Only doctors of the selected specialty, never unrelated specialists
    assert {d["specialty"] for d in body["doctors"]} == {specialty}
    assert body["doctor_source"] == "sqlite_specialist"


def test_oncologist_examples_present(client):
    names = {d["name"] for d in chat(client, symptoms="cancer")["doctors"]}
    assert {"Dr. Suresh Kumar", "Dr. Divya Rao", "Dr. Kiran Sharma"} <= names


def test_every_specialty_has_at_least_three_active_demo_doctors():
    counts = Counter(row[2] for row in SAMPLE_SPECIALISTS if row[8])
    assert len(counts) == 17 and min(counts.values()) >= 3


def test_doctor_cards_have_all_fields(client):
    doc = chat(client, symptoms="cancer")["doctors"][0]
    for field in ["doctor_id", "name", "qualification", "specialty", "specialist_title",
                  "experience_years", "description", "available_days", "available_slots"]:
        assert doc[field] not in (None, "", [])
    assert doc["is_demo"] is True
    assert doc["specialist_title"] == "Oncologist"


def test_doctors_sorted_consistently(client):
    first = [d["name"] for d in chat(client, symptoms="heart disease")["doctors"]]
    second = [d["name"] for d in chat(client, symptoms="heart disease")["doctors"]]
    assert first == second == sorted(first)


# 4. Inactive doctors are excluded
def test_inactive_doctors_excluded(client, db):
    names = [d["name"] for d in chat(client, symptoms="heart disease")["doctors"]]
    assert "Dr. Gopal Iyer" not in names                # inactive specialist in seed data
    assert "Dr. John Mathew" not in [d["name"] for d in chat(client, symptoms="cold")["doctors"]]
    db.execute(update(Specialist).where(Specialist.doctor_id == "SP019").values(active=False))
    db.commit()
    assert "Dr. Anil Kumar" not in [d["name"] for d in chat(client, symptoms="heart disease")["doctors"]]


def test_fully_booked_doctor_dropped_others_still_shown(db):
    gp = MagicMock(wraps=ExcelGPService())
    sp = SQLiteSpecialistService(db)
    full = {s for d in sp.find_doctors("Neurology") if d.doctor_id == "SP005" for s in d.all_slots}
    booked = lambda doctor_id: full if doctor_id == "SP005" else set()  # noqa: E731
    result = DoctorDispatcher(gp, MagicMock(wraps=sp), booked).dispatch(
        AnalysisResult(priority="MEDIUM", route="SPECIALIST", specialty="Neurology", reason="t"))
    ids = [r.doctor.doctor_id for r in result.doctors]
    assert "SP005" not in ids and len(ids) == 2
    gp.find_doctors.assert_not_called()


# 5 + 6. Doctor selection and booking: the patient can book ANY recommended doctor
def test_select_second_doctor_and_book(client):
    body = chat(client, symptoms="cancer")
    chosen = body["doctors"][1]
    r = client.post("/api/appointments", json={
        "log_id": body["log_id"], "doctor_id": chosen["doctor_id"], "slot": chosen["available_slots"][0]})
    assert r.status_code == 201
    assert r.json()["doctor_name"] == chosen["name"]
    log = client.get("/api/logs").json()[0]
    assert log["doctor_id"] == chosen["doctor_id"]           # booked doctor stored on the log
    assert chosen["name"] in log["recommended_doctor_names"]


def test_cannot_book_doctor_that_was_not_recommended(client):
    body = chat(client, symptoms="cancer")                     # oncologists only
    r = client.post("/api/appointments", json={
        "log_id": body["log_id"], "doctor_id": "SP001", "slot": "Mon 09:00"})  # a cardiologist
    assert r.status_code == 404


def test_slot_must_belong_to_selected_doctor(client):
    body = chat(client, symptoms="cancer")
    a, b = body["doctors"][0], body["doctors"][1]
    bad = next(s for s in b["available_slots"] if s not in a["available_slots"])
    r = client.post("/api/appointments", json={"log_id": body["log_id"], "doctor_id": a["doctor_id"], "slot": bad})
    assert r.status_code == 400


# 7. Double booking prevented, and the slot disappears for the next patient
def test_double_booking_prevented_for_multi_doctor(client):
    b1 = chat(client, patient_id="A1", symptoms="diabetes")
    b2 = chat(client, patient_id="A2", symptoms="diabetes")
    doc = b1["doctors"][0]
    slot = doc["available_slots"][0]
    assert client.post("/api/appointments", json={
        "log_id": b1["log_id"], "doctor_id": doc["doctor_id"], "slot": slot}).status_code == 201
    second = client.post("/api/appointments", json={
        "log_id": b2["log_id"], "doctor_id": doc["doctor_id"], "slot": slot})
    assert second.status_code == 409 and "another slot" in second.json()["detail"]
    b3 = chat(client, patient_id="A3", symptoms="diabetes")
    same = next(d for d in b3["doctors"] if d["doctor_id"] == doc["doctor_id"])
    assert slot not in same["available_slots"]


# 8-10. Source isolation with multiple doctors
@pytest.mark.parametrize("symptoms,expected", [
    ("severe chest pain", {"excel": 0, "sqlite": 0}),
    ("mild cold", {"excel": 1, "sqlite": 0}),
    ("cancer", {"excel": 0, "sqlite": 1}),
])
def test_one_source_with_lists(client, monkeypatch, symptoms, expected):
    calls = {"excel": 0, "sqlite": 0}
    real_gp, real_sp = ExcelGPService.find_doctors, SQLiteSpecialistService.find_doctors

    def gp_spy(self):
        calls["excel"] += 1
        return real_gp(self)

    def sp_spy(self, specialty):
        calls["sqlite"] += 1
        return real_sp(self, specialty)

    monkeypatch.setattr(ExcelGPService, "find_doctors", gp_spy)
    monkeypatch.setattr(SQLiteSpecialistService, "find_doctors", sp_spy)
    body = chat(client, symptoms=symptoms)
    assert calls == expected
    if expected["excel"]:
        assert all(d["doctor_id"].startswith("GP") for d in body["doctors"])
    if expected["sqlite"]:
        assert all(d["doctor_id"].startswith("SP") for d in body["doctors"])


# 11. Missing specialists return REFER
def test_all_specialists_inactive_returns_refer(client, db):
    db.execute(update(Specialist).where(Specialist.specialty == "Rheumatology").values(active=False))
    db.commit()
    body = chat(client, symptoms="arthritis")
    assert body["outcome"] == "REFER" and body["doctors"] == []
    assert "Rheumatologist" in body["referral"]


# Upgrade path: a database created by version 1.0 still works
def test_old_database_is_upgraded(tmp_path):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript("""
        CREATE TABLE specialists (id INTEGER PRIMARY KEY, doctor_id VARCHAR(20) UNIQUE, name VARCHAR(100),
            specialty VARCHAR(50), qualification VARCHAR(100), available_days VARCHAR(100),
            slot_times VARCHAR(200), description TEXT, active BOOLEAN);
        INSERT INTO specialists VALUES (1,'SP001','Dr. Ananya Rao','Cardiology','MD','Mon','09:00','x',1);
        CREATE TABLE triage_logs (id INTEGER PRIMARY KEY, created_at DATETIME, patient_id VARCHAR(64),
            status VARCHAR(20), doctor_id VARCHAR(20), doctor_name VARCHAR(100));
    """)
    con.close()
    engine = create_engine(f"sqlite:///{path}")
    database.init_db(engine)
    with database.Session(engine) as s:
        rows = list(s.scalars(select(Specialist)))
        assert len(rows) == len(SAMPLE_SPECIALISTS)              # missing ones added, no duplicates
        sp001 = next(r for r in rows if r.doctor_id == "SP001")
        assert sp001.experience_years == 14 and sp001.is_demo is True   # backfilled
    cols = {c[1] for c in sqlite3.connect(path).execute("PRAGMA table_info(triage_logs)")}
    assert {"recommended_doctor_ids", "recommended_doctor_names"} <= cols   # columns added
