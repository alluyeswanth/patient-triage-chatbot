"""SQLAlchemy ORM models: Specialists, Appointments, Triage Logs."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Specialist(Base):
    __tablename__ = "specialists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    doctor_id: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    specialty: Mapped[str] = mapped_column(String(50), index=True)
    qualification: Mapped[str] = mapped_column(String(100))
    available_days: Mapped[str] = mapped_column(String(100))  # "Mon,Wed,Fri"
    slot_times: Mapped[str] = mapped_column(String(200))      # "09:00,10:00"
    description: Mapped[str] = mapped_column(Text, default="")
    experience_years: Mapped[int | None] = mapped_column(Integer, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool | None] = mapped_column(Boolean, nullable=True, default=True)  # sample data flag


class Appointment(Base):
    __tablename__ = "appointments"
    # The database itself refuses a second booking for the same doctor + slot.
    __table_args__ = (UniqueConstraint("doctor_id", "slot", name="uq_doctor_slot"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    log_id: Mapped[int] = mapped_column(Integer, index=True)
    patient_id: Mapped[str] = mapped_column(String(32), index=True)
    doctor_id: Mapped[str] = mapped_column(String(20))
    doctor_name: Mapped[str] = mapped_column(String(100))
    doctor_source: Mapped[str] = mapped_column(String(30))  # "excel_gp" | "sqlite_specialist"
    slot: Mapped[str] = mapped_column(String(30))            # "Mon 09:00"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TriageLog(Base):
    __tablename__ = "triage_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    patient_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    age: Mapped[int | None] = mapped_column(Integer, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    symptoms: Mapped[str | None] = mapped_column(Text, nullable=True)
    days_suffering: Mapped[int | None] = mapped_column(Integer, nullable=True)
    existing_conditions: Mapped[str | None] = mapped_column(Text, nullable=True)
    priority: Mapped[str | None] = mapped_column(String(10), nullable=True)
    route: Mapped[str | None] = mapped_column(String(30), nullable=True)
    specialty: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    analyzer: Mapped[str | None] = mapped_column(String(20), nullable=True)  # "rules" | "openai"
    doctor_source: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # All doctors shown to the patient (comma-separated), so booking can verify the choice.
    recommended_doctor_ids: Mapped[str | None] = mapped_column(Text, nullable=True)
    recommended_doctor_names: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Filled in when the patient books: the doctor they chose.
    doctor_id: Mapped[str | None] = mapped_column(String(20), nullable=True)
    doctor_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # "emergency" | "doctor_found" | "refer" | "invalid_input" | "error"
    status: Mapped[str] = mapped_column(String(20))
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
