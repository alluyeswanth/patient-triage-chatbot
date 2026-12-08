"""Doctor data sources. Each request may use exactly ONE of these."""
from dataclasses import dataclass, field

EXCEL_GP_SOURCE = "excel_gp"
SQLITE_SPECIALIST_SOURCE = "sqlite_specialist"


def split_list(value) -> list[str]:
    """'Mon, Wed,Fri' -> ['Mon', 'Wed', 'Fri']"""
    if value is None:
        return []
    return [part.strip() for part in str(value).split(",") if part.strip()]


@dataclass
class Doctor:
    doctor_id: str
    name: str
    qualification: str
    specialty: str
    available_days: list[str] = field(default_factory=list)
    slot_times: list[str] = field(default_factory=list)
    description: str = ""
    experience_years: int | None = None
    is_demo: bool = True

    @property
    def all_slots(self) -> list[str]:
        """Every bookable slot, e.g. 'Mon 09:00'."""
        return [f"{day} {time}" for day in self.available_days for time in self.slot_times]
