"""One-doctor-source-per-request rule, proven with spies on both services."""
from unittest.mock import MagicMock

import pytest
from sqlalchemy import update

from dispatcher import DoctorDispatcher
from doctor_sources.excel_gp import ExcelGPService
from doctor_sources.sqlite_specialist import SQLiteSpecialistService
from main import get_gp_service, app
from models import Specialist
from schemas import AnalysisResult
from tests.conftest import patient


def make_dispatcher(db, gp_path=None):
    gp = ExcelGPService(gp_path) if gp_path else ExcelGPService()
    sp = SQLiteSpecialistService(db)
    gp_spy = MagicMock(wraps=gp)
    sp_spy = MagicMock(wraps=sp)
    return DoctorDispatcher(gp_spy, sp_spy), gp_spy, sp_spy


def analysis(route, specialty=None):
    return AnalysisResult(priority="LOW", route=route, specialty=specialty, reason="test")


# ---------- unit level ----------
def test_emergency_accesses_no_doctor_source(db):
    d, gp, sp = make_dispatcher(db)
    result = d.dispatch(analysis("EMERGENCY"))
    assert result.status == "emergency" and result.doctors == [] and result.source is None
    assert result.emergency_instructions
    gp.find_doctors.assert_not_called()
    sp.find_doctors.assert_not_called()


def test_gp_uses_excel_only(db):
    d, gp, sp = make_dispatcher(db)
    result = d.dispatch(analysis("GENERAL_PHYSICIAN"))
    assert result.status == "doctor_found" and result.source == "excel_gp"
    assert all(r.doctor.doctor_id.startswith("GP") for r in result.doctors)
    gp.find_doctors.assert_called_once()
    sp.find_doctors.assert_not_called()


def test_specialist_uses_sqlite_only(db):
    d, gp, sp = make_dispatcher(db)
    result = d.dispatch(analysis("SPECIALIST", "Neurology"))
    assert result.status == "doctor_found" and result.source == "sqlite_specialist"
    assert {r.doctor.specialty for r in result.doctors} == {"Neurology"}
    sp.find_doctors.assert_called_once_with("Neurology")
    gp.find_doctors.assert_not_called()


def test_inactive_gp_is_never_recommended(db):
    ids = {doc.doctor_id for doc in ExcelGPService().find_doctors()}
    assert "GP005" not in ids and len(ids) == 7


# ---------- missing doctor fallback ----------
def test_missing_gp_returns_referral_without_touching_sqlite(db, tmp_path):
    d, gp, sp = make_dispatcher(db, gp_path=tmp_path / "missing.xlsx")
    result = d.dispatch(analysis("GENERAL_PHYSICIAN"))
    assert result.status == "refer" and result.doctors == []
    assert "general physician" in result.referral
    sp.find_doctors.assert_not_called()


def test_missing_specialist_returns_referral_without_touching_excel(db):
    db.execute(update(Specialist).where(Specialist.specialty == "Cardiology").values(active=False))
    db.commit()
    d, gp, sp = make_dispatcher(db)
    result = d.dispatch(analysis("SPECIALIST", "Cardiology"))
    assert result.status == "refer" and result.doctors == []
    assert "Cardiologist" in result.referral
    gp.find_doctors.assert_not_called()


def test_fully_booked_doctors_lead_to_referral(db):
    gp = MagicMock(wraps=ExcelGPService())
    sp = MagicMock(wraps=SQLiteSpecialistService(db))
    everything_booked = lambda doctor_id: set(  # noqa: E731
        s for doc in ExcelGPService().find_doctors() for s in doc.all_slots)
    result = DoctorDispatcher(gp, sp, everything_booked).dispatch(analysis("GENERAL_PHYSICIAN"))
    assert result.status == "refer"
    sp.find_doctors.assert_not_called()


# ---------- API level: spy on the real classes ----------
@pytest.fixture()
def spies(monkeypatch):
    calls = {"excel": 0, "sqlite": 0}
    real_gp, real_sp = ExcelGPService.find_doctors, SQLiteSpecialistService.find_doctors

    def gp_spy(self, *a, **k):
        calls["excel"] += 1
        return real_gp(self, *a, **k)

    def sp_spy(self, *a, **k):
        calls["sqlite"] += 1
        return real_sp(self, *a, **k)

    monkeypatch.setattr(ExcelGPService, "find_doctors", gp_spy)
    monkeypatch.setattr(SQLiteSpecialistService, "find_doctors", sp_spy)
    return calls


@pytest.mark.parametrize("symptoms,expected", [
    ("chest pain and sweating", {"excel": 0, "sqlite": 0}),
    ("mild fever and runny nose", {"excel": 1, "sqlite": 0}),
    ("itchy skin rash", {"excel": 0, "sqlite": 1}),
])
def test_api_uses_exactly_one_source(client, spies, symptoms, expected):
    r = client.post("/api/chat", json=patient(symptoms=symptoms))
    assert r.status_code == 200
    assert spies == expected


def test_api_gp_referral_never_falls_back(client, spies, tmp_path):
    app.dependency_overrides[get_gp_service] = lambda: ExcelGPService(tmp_path / "none.xlsx")
    r = client.post("/api/chat", json=patient())
    body = r.json()
    assert body["route"] == "GENERAL_PHYSICIAN" and body["doctors"] == []
    assert body["referral"]
    assert spies == {"excel": 1, "sqlite": 0}
