"""Appointment Service: booking with double-booking prevention."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import Appointment


class SlotAlreadyBookedError(Exception):
    pass


def get_booked_slots(db: Session, doctor_id: str) -> set[str]:
    return set(db.scalars(select(Appointment.slot).where(Appointment.doctor_id == doctor_id)))


def book_appointment(db: Session, *, log_id: int, patient_id: str, doctor_id: str,
                     doctor_name: str, doctor_source: str, slot: str) -> Appointment:
    """Insert an appointment. The UNIQUE(doctor_id, slot) constraint stops double booking,
    even if two requests arrive at the same moment."""
    appt = Appointment(log_id=log_id, patient_id=patient_id, doctor_id=doctor_id,
                       doctor_name=doctor_name, doctor_source=doctor_source, slot=slot)
    db.add(appt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise SlotAlreadyBookedError(f"Slot '{slot}' is already booked for this doctor.") from None
    db.refresh(appt)
    return appt
