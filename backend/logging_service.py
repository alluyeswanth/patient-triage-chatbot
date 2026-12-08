"""Logging Service: stores every triage request (including invalid ones)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import TriageLog


def create_log(db: Session, **fields) -> TriageLog:
    log = TriageLog(**fields)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def list_logs(db: Session, limit: int = 100) -> list[TriageLog]:
    stmt = select(TriageLog).order_by(TriageLog.id.desc()).limit(limit)
    return list(db.scalars(stmt))


def get_log(db: Session, log_id: int) -> TriageLog | None:
    return db.get(TriageLog, log_id)


def record_booking(db: Session, log: TriageLog, doctor_id: str, doctor_name: str) -> None:
    """Remember which of the recommended doctors the patient actually booked."""
    log.doctor_id = doctor_id
    log.doctor_name = doctor_name
    db.commit()
