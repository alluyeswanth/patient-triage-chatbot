"""SQLite specialist service: reads specialists from the SQLite database only."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from doctor_sources import Doctor, split_list
from models import Specialist


class SQLiteSpecialistService:
    def __init__(self, db: Session):
        self.db = db

    def find_doctors(self, specialty: str) -> list[Doctor]:
        """All ACTIVE specialists of exactly this department, sorted by name."""
        stmt = (
            select(Specialist)
            .where(Specialist.specialty == specialty, Specialist.active.is_(True))
            .order_by(Specialist.name, Specialist.doctor_id)
        )
        return [_to_doctor(s) for s in self.db.scalars(stmt)]

    def get_doctor(self, doctor_id: str) -> Doctor | None:
        s = self.db.scalar(select(Specialist).where(
            Specialist.doctor_id == doctor_id, Specialist.active.is_(True)))
        return _to_doctor(s) if s else None


def _to_doctor(s: Specialist) -> Doctor:
    return Doctor(
        doctor_id=s.doctor_id, name=s.name, qualification=s.qualification,
        specialty=s.specialty, available_days=split_list(s.available_days),
        slot_times=split_list(s.slot_times), description=s.description,
        experience_years=s.experience_years, is_demo=s.is_demo is not False,
    )
