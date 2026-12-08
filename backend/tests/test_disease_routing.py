"""Disease-to-specialist routing: 50+ cases using symptoms AND existing conditions."""
from unittest.mock import MagicMock

import pytest
from sqlalchemy import func, select, update

import database
from condition_mapping import CONDITION_RULES, SPECIALIST_TITLES
from dispatcher import DoctorDispatcher
from doctor_sources.excel_gp import ExcelGPService
from doctor_sources.sqlite_specialist import SQLiteSpecialistService
from models import Specialist
from schemas import ChatRequest
from symptom_analyzer import analyze_symptoms
from tests.conftest import patient


def analyze(symptoms, conditions="", age=30, days=3):
    return analyze_symptoms(ChatRequest(patient_id="P1", age=age, gender="female", symptoms=symptoms,
                                        days_suffering=days, existing_conditions=conditions))


# (symptoms, existing_conditions, expected specialist title)
DISEASE_CASES = [
    # --- the 12 required cases ---
    ("cancer", "", "Oncologist"),
    ("HIV", "", "Infectious Disease Specialist"),
    ("diabetes", "", "Endocrinologist"),
    ("heart disease", "", "Cardiologist"),
    ("kidney disease", "", "Nephrologist"),
    ("asthma", "", "Pulmonologist"),
    ("migraine", "", "Neurologist"),
    ("arthritis", "", "Rheumatologist"),
    ("gastritis", "", "Gastroenterologist"),
    ("common cold", "", "General Physician"),
    ("mild fever", "", "General Physician"),
    # --- the reported bug ---
    ("Cancer", "HIV", "Oncologist"),
    # --- every other mapping row ---
    ("brain tumor", "", "Oncologist"),
    ("AIDS", "", "Infectious Disease Specialist"),
    ("high blood pressure", "", "Cardiologist"),
    ("hypertension", "", "Cardiologist"),
    ("thyroid problem", "", "Endocrinologist"),
    ("kidney stones", "", "Urologist"),
    ("COPD", "", "Pulmonologist"),
    ("skin cancer", "", "Oncologist"),
    ("skin infection on my leg", "", "Dermatologist"),
    ("psoriasis patches", "", "Dermatologist"),
    ("bone fracture in wrist", "", "Orthopedist"),
    ("epilepsy", "", "Neurologist"),
    ("parkinson's disease", "", "Neurologist"),
    ("liver disease", "", "Gastroenterologist"),
    ("stomach ulcer", "", "Gastroenterologist"),
    ("sinusitis", "", "ENT Specialist"),
    ("hearing problem", "", "ENT Specialist"),
    ("PCOS", "", "Gynecologist"),
    ("endometriosis", "", "Gynecologist"),
    ("depression", "", "Psychiatrist"),
    ("anxiety disorder", "", "Psychiatrist"),
    ("glaucoma", "", "Ophthalmologist"),
    ("cataract", "", "Ophthalmologist"),
    ("prostate problems", "", "Urologist"),
    # --- existing conditions as context ---
    ("persistent fever and weight loss", "HIV", "Infectious Disease Specialist"),
    ("unusual lump and persistent pain", "Cancer", "Oncologist"),
    ("feeling tired", "type 2 diabetes", "Endocrinologist"),
    ("feeling weak", "chronic kidney disease", "Nephrologist"),
    ("mild cough", "asthma", "Pulmonologist"),
    ("swelling in feet", "heart failure", "Cardiologist"),
    ("low mood", "depression", "Psychiatrist"),
    ("joint stiffness in the morning", "rheumatoid arthritis", "Rheumatologist"),
    # --- current complaint wins a tie with an unrelated condition ---
    ("knee pain", "diabetes", "Orthopedist"),
    ("itchy skin rash", "hypertension", "Dermatologist"),
    # --- GP cases (mild / unclear, no specialist signs) ---
    ("mild cough", "", "General Physician"),
    ("general weakness", "", "General Physician"),
    ("sore throat and runny nose", "", "General Physician"),
    ("no history of cancer, just a mild cold", "", "General Physician"),
    ("mild fever", "none", "General Physician"),
]


@pytest.mark.parametrize("symptoms,conditions,expected", DISEASE_CASES)
def test_disease_routing(symptoms, conditions, expected):
    result = analyze(symptoms, conditions)
    assert result.specialist_title == expected
    if expected == "General Physician":
        assert result.route == "GENERAL_PHYSICIAN"
    else:
        assert result.route == "SPECIALIST"
        assert SPECIALIST_TITLES[result.specialty] == expected


def test_at_least_40_disease_cases():
    assert len(DISEASE_CASES) >= 40


def test_both_fields_are_reported_as_context():
    result = analyze("Cancer", "HIV")
    assert "Cancer / tumor (mentioned in symptoms)" in result.detected_conditions
    assert "HIV/AIDS (existing condition)" in result.detected_conditions


def test_existing_condition_changes_routing():
    assert analyze("persistent fever").route == "GENERAL_PHYSICIAN"
    assert analyze("persistent fever", "HIV").specialist_title == "Infectious Disease Specialist"


def test_symptom_alone_does_not_claim_a_diagnosis():
    result = analyze("unusual lump")
    assert result.specialist_title == "Oncologist"
    assert "not a diagnosis" in result.reason
    assert result.detected_conditions == ["Unexplained lump (mentioned in symptoms)"]


@pytest.mark.parametrize("symptoms,conditions", [
    ("severe chest pain", ""),
    ("severe chest pain", "cancer"),
    ("difficulty breathing", "asthma"),
    ("face drooping and slurred speech", "hypertension"),
    ("unconscious", "diabetes"),
    ("heavy bleeding", "liver disease"),
    ("repeated seizures", "epilepsy"),
])
def test_emergency_always_takes_priority(symptoms, conditions):
    result = analyze(symptoms, conditions)
    assert result.route == "EMERGENCY" and result.specialty is None


def test_existing_condition_alone_is_not_an_emergency():
    # "epilepsy" as background history is context, not an emergency sign
    assert analyze("mild headache", "epilepsy").route == "SPECIALIST"


def test_children_still_go_to_pediatrics_with_context():
    result = analyze("fever", "asthma", age=8)
    assert result.specialty == "Pediatrics"
    assert "Asthma (existing condition)" in result.detected_conditions


def test_every_mapped_specialty_has_a_seeded_doctor(db):
    seeded = set(db.scalars(select(Specialist.specialty)))
    assert {rule.specialty for rule in CONDITION_RULES} <= seeded
    assert set(SPECIALIST_TITLES) <= seeded
    assert len(seeded) == 17


def test_seed_adds_missing_without_duplicates(db):
    assert database.seed_specialists(db) == 0          # already seeded: nothing added
    db.execute(Specialist.__table__.delete().where(Specialist.doctor_id == "SP009"))
    db.commit()
    assert database.seed_specialists(db) == 1          # only the missing one comes back
    from seed_data import SAMPLE_SPECIALISTS
    assert db.scalar(select(func.count()).select_from(Specialist)) == len(SAMPLE_SPECIALISTS)
    ids = list(db.scalars(select(Specialist.doctor_id)))
    assert len(ids) == len(set(ids))


def test_missing_oncologist_returns_refer_without_excel(db):
    db.execute(update(Specialist).where(Specialist.specialty == "Oncology").values(active=False))
    db.commit()
    gp = MagicMock(wraps=ExcelGPService())
    sp = MagicMock(wraps=SQLiteSpecialistService(db))
    result = DoctorDispatcher(gp, sp).dispatch(analyze("cancer"))
    assert result.status == "refer" and result.doctors == []
    assert "Oncologist" in result.referral and result.referral.startswith("REFER")
    gp.find_doctors.assert_not_called()


# ---------- API level ----------
def test_api_cancer_hiv_bug_is_fixed(client):
    body = client.post("/api/chat", json=patient(symptoms="Cancer", existing_conditions="HIV")).json()
    assert body["route"] == "SPECIALIST" and body["outcome"] == "DOCTOR_FOUND"
    assert body["specialist_title"] == "Oncologist"
    assert "Dr. Nandini Bose" in [d["name"] for d in body["doctors"]]
    assert {d["specialty"] for d in body["doctors"]} == {"Oncology"}
    assert body["doctor_source"] == "sqlite_specialist"
    assert body["submitted_symptoms"] == "Cancer" and body["existing_conditions"] == "HIV"
    assert body["detected_conditions"] and body["doctors"][0]["available_slots"] and body["next_steps"]
    assert body["disclaimer"]


def test_api_hiv_context_routes_to_infectious_disease(client):
    body = client.post("/api/chat", json=patient(
        symptoms="persistent fever and weight loss", existing_conditions="HIV")).json()
    assert body["specialist_title"] == "Infectious Disease Specialist"
    assert "SP010" in [d["doctor_id"] for d in body["doctors"]]


def test_api_refer_outcome(client, db):
    db.execute(update(Specialist).where(Specialist.specialty == "Nephrology").values(active=False))
    db.commit()
    body = client.post("/api/chat", json=patient(symptoms="kidney disease")).json()
    assert body["outcome"] == "REFER" and body["doctors"] == []
    assert "Nephrologist" in body["referral"]
    logs = client.get("/api/logs").json()
    assert logs[0]["status"] == "refer" and logs[0]["doctor_source"] == "sqlite_specialist"


def test_api_disease_request_uses_only_sqlite(client, monkeypatch):
    calls = {"excel": 0, "sqlite": 0}
    real_sp = SQLiteSpecialistService.find_doctors

    def gp_spy(self):
        calls["excel"] += 1
        return []

    def sp_spy(self, specialty):
        calls["sqlite"] += 1
        return real_sp(self, specialty)

    monkeypatch.setattr(ExcelGPService, "find_doctors", gp_spy)
    monkeypatch.setattr(SQLiteSpecialistService, "find_doctors", sp_spy)
    client.post("/api/chat", json=patient(symptoms="cancer", existing_conditions="HIV"))
    assert calls == {"excel": 0, "sqlite": 1}


def test_api_booking_still_works_for_new_specialist(client):
    body = client.post("/api/chat", json=patient(symptoms="diabetes")).json()
    r = client.post("/api/appointments", json={
        "log_id": body["log_id"], "doctor_id": body["doctors"][0]["doctor_id"],
        "slot": body["doctors"][0]["available_slots"][0]})
    assert r.status_code == 201
