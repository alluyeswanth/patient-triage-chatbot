"""Pydantic v2 request/response schemas and shared constants."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from condition_mapping import SPECIALIST_TITLES

Route = Literal["EMERGENCY", "GENERAL_PHYSICIAN", "SPECIALIST"]
Priority = Literal["HIGH", "MEDIUM", "LOW"]

SPECIALTIES = tuple(SPECIALIST_TITLES)  # all 17 departments

MEDICAL_DISCLAIMER = (
    "This chatbot is not a medical diagnosis system. It gives general triage "
    "guidance only and does not replace a qualified doctor. If you feel your "
    "condition is serious or getting worse, call your local emergency number "
    "or go to the nearest emergency department."
)


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    patient_id: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    age: int = Field(ge=0, le=120)
    gender: Literal["male", "female", "other"]
    symptoms: str = Field(min_length=3, max_length=1000)
    days_suffering: int = Field(ge=0, le=3650)
    existing_conditions: str = Field(default="", max_length=500)

    @field_validator("gender", mode="before")
    @classmethod
    def lower_gender(cls, v):
        return v.strip().lower() if isinstance(v, str) else v


class AnalysisResult(BaseModel):
    """Output of any analyzer (rule-based or LLM)."""
    priority: Priority
    route: Route
    specialty: str | None = None
    reason: str
    specialist_title: str | None = None
    detected_conditions: list[str] = []
    matched_keywords: list[str] = []
    analyzer: Literal["rules", "openai"] = "rules"


class DoctorOut(BaseModel):
    doctor_id: str
    name: str
    qualification: str
    specialty: str
    specialist_title: str
    experience_years: int | None
    available_days: list[str]
    slot_times: list[str]
    available_slots: list[str]   # free slots for THIS doctor
    description: str
    is_demo: bool = True


class ChatResponse(BaseModel):
    log_id: int
    message: str
    outcome: Literal["EMERGENCY", "DOCTOR_FOUND", "REFER"]
    submitted_symptoms: str
    existing_conditions: str
    detected_conditions: list[str]
    priority: Priority
    route: Route
    specialty: str | None
    specialist_title: str | None
    reason: str
    analyzer: str
    emergency: bool
    emergency_instructions: list[str]
    doctors: list[DoctorOut]     # ALL matching available doctors from ONE source
    doctor_source: str | None
    referral: str | None
    next_steps: list[str]
    disclaimer: str = MEDICAL_DISCLAIMER


class AppointmentRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    log_id: int = Field(ge=1)
    doctor_id: str = Field(min_length=1, max_length=20)
    slot: str = Field(min_length=3, max_length=30)


class AppointmentResponse(BaseModel):
    appointment_id: int
    patient_id: str
    doctor_id: str
    doctor_name: str
    slot: str
    message: str
    disclaimer: str = MEDICAL_DISCLAIMER


class LogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    patient_id: str | None
    age: int | None
    gender: str | None
    symptoms: str | None
    days_suffering: int | None
    existing_conditions: str | None
    priority: str | None
    route: str | None
    specialty: str | None
    reason: str | None
    analyzer: str | None
    doctor_source: str | None
    recommended_doctor_names: str | None
    doctor_id: str | None
    doctor_name: str | None
    status: str
    error: str | None
