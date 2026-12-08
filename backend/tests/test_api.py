"""API tests: health, chat, logs, booking, validation and logging."""
from schemas import MEDICAL_DISCLAIMER
from tests.conftest import patient


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "version": "1.2.0", "llm_enabled": False}


def test_emergency_response(client):
    r = client.post("/api/chat", json=patient(symptoms="crushing chest pain"))
    body = r.json()
    assert r.status_code == 200
    assert body["route"] == "EMERGENCY" and body["emergency"] is True
    assert body["doctors"] == [] and body["doctor_source"] is None
    assert len(body["emergency_instructions"]) >= 3
    assert body["disclaimer"] == MEDICAL_DISCLAIMER


def test_gp_response_has_doctor_slots_and_disclaimer(client):
    body = client.post("/api/chat", json=patient()).json()
    assert body["route"] == "GENERAL_PHYSICIAN"
    assert body["doctor_source"] == "excel_gp"
    ravi = next(d for d in body["doctors"] if d["doctor_id"] == "GP001")
    assert "Mon 09:00" in ravi["available_slots"]
    assert body["next_steps"] and body["disclaimer"] == MEDICAL_DISCLAIMER


def test_specialist_response(client):
    body = client.post("/api/chat", json=patient(symptoms="knee pain after running")).json()
    assert body["route"] == "SPECIALIST" and body["specialty"] == "Orthopedics"
    assert body["doctor_source"] == "sqlite_specialist"
    assert "Dr. Arjun Menon" in [d["name"] for d in body["doctors"]]


def test_every_response_has_disclaimer(client):
    for s in ["chest pain", "mild cold", "skin rash"]:
        assert client.post("/api/chat", json=patient(symptoms=s)).json()["disclaimer"]


# ---------- booking ----------
def _recommend(client, **kw):
    return client.post("/api/chat", json=patient(**kw)).json()


def test_book_appointment(client):
    rec = _recommend(client)
    r = client.post("/api/appointments", json={
        "log_id": rec["log_id"], "doctor_id": "GP001", "slot": "Mon 09:00"})
    assert r.status_code == 201
    assert "confirmed" in r.json()["message"]


def test_double_booking_is_prevented(client):
    rec1 = _recommend(client, patient_id="P001")
    rec2 = _recommend(client, patient_id="P002")
    first = client.post("/api/appointments", json={
        "log_id": rec1["log_id"], "doctor_id": "GP001", "slot": "Mon 09:00"})
    second = client.post("/api/appointments", json={
        "log_id": rec2["log_id"], "doctor_id": "GP001", "slot": "Mon 09:00"})
    assert first.status_code == 201
    assert second.status_code == 409
    # and the booked slot is no longer offered
    rec3 = _recommend(client, patient_id="P003")
    ravi = next(d for d in rec3["doctors"] if d["doctor_id"] == "GP001")
    assert "Mon 09:00" not in ravi["available_slots"]


def test_unique_constraint_in_database(db):
    import pytest

    import appointments
    kw = dict(log_id=1, patient_id="P1", doctor_id="SP001", doctor_name="X",
              doctor_source="sqlite_specialist", slot="Mon 09:00")
    appointments.book_appointment(db, **kw)
    with pytest.raises(appointments.SlotAlreadyBookedError):
        appointments.book_appointment(db, **{**kw, "patient_id": "P2"})


def test_booking_rejects_invalid_slot(client):
    rec = _recommend(client)
    r = client.post("/api/appointments", json={
        "log_id": rec["log_id"], "doctor_id": "GP001", "slot": "Sun 23:00"})
    assert r.status_code == 400


def test_booking_rejects_wrong_doctor(client):
    rec = _recommend(client)
    r = client.post("/api/appointments", json={
        "log_id": rec["log_id"], "doctor_id": "SP001", "slot": "Mon 09:00"})
    assert r.status_code == 404


def test_cannot_book_for_emergency(client):
    rec = _recommend(client, symptoms="seizure")
    r = client.post("/api/appointments", json={
        "log_id": rec["log_id"], "doctor_id": "GP001", "slot": "Mon 09:00"})
    assert r.status_code == 404


# ---------- validation + logging ----------
def test_invalid_input_returns_422_and_is_logged(client):
    r = client.post("/api/chat", json=patient(patient_id="P9", age=200, symptoms=""))
    assert r.status_code == 422
    fields = {e["field"] for e in r.json()["errors"]}
    assert {"age", "symptoms"} <= fields
    logs = client.get("/api/logs").json()
    assert logs[0]["status"] == "invalid_input"
    assert logs[0]["patient_id"] == "P9"
    assert "age" in logs[0]["error"]


def test_missing_fields_and_bad_gender(client):
    r = client.post("/api/chat", json={"patient_id": "P1", "gender": "robot"})
    assert r.status_code == 422


def test_bad_patient_id_characters(client):
    assert client.post("/api/chat", json=patient(patient_id="P1; DROP TABLE")).status_code == 422


def test_non_json_body(client):
    r = client.post("/api/chat", content="not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_logs_store_requests_newest_first(client):
    client.post("/api/chat", json=patient(patient_id="A1"))
    client.post("/api/chat", json=patient(patient_id="A2", symptoms="chest pain"))
    logs = client.get("/api/logs").json()
    assert [l["patient_id"] for l in logs[:2]] == ["A2", "A1"]
    assert logs[0]["status"] == "emergency" and logs[0]["doctor_source"] is None
    assert logs[1]["status"] == "doctor_found" and logs[1]["doctor_source"] == "excel_gp"


def test_logs_limit_validation(client):
    assert client.get("/api/logs?limit=0").status_code == 422
