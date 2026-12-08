"""Excel GP service: reads general physicians from data/gp_doctors.xlsx only."""
from pathlib import Path

from openpyxl import load_workbook

from doctor_sources import Doctor, split_list

DEFAULT_GP_FILE = Path(__file__).resolve().parent.parent / "data" / "gp_doctors.xlsx"
REQUIRED_COLUMNS = ["doctor_id", "name", "qualification", "available_days",
                    "slot_times", "description", "active"]
OPTIONAL_COLUMNS = ["experience_years", "demo_data"]


class ExcelGPService:
    def __init__(self, path: Path = DEFAULT_GP_FILE):
        self.path = Path(path)

    def find_doctors(self) -> list[Doctor]:
        """Return ALL active GPs, sorted by name. Missing file -> empty list (caller refers)."""
        if not self.path.exists():
            return []
        wb = load_workbook(self.path, read_only=True, data_only=True)
        try:
            rows = wb.active.iter_rows(values_only=True)
            header = [str(h).strip().lower() if h else "" for h in next(rows, [])]
            if any(col not in header for col in REQUIRED_COLUMNS):
                return []
            idx = {col: header.index(col) for col in REQUIRED_COLUMNS + OPTIONAL_COLUMNS if col in header}
            doctors = []
            for row in rows:
                if not row or row[idx["doctor_id"]] in (None, ""):
                    continue
                if not _is_active(row[idx["active"]]):
                    continue
                doctors.append(Doctor(
                    doctor_id=str(row[idx["doctor_id"]]).strip(),
                    name=str(row[idx["name"]]).strip(),
                    qualification=str(row[idx["qualification"]] or "").strip(),
                    specialty="General Physician",
                    available_days=split_list(row[idx["available_days"]]),
                    slot_times=split_list(row[idx["slot_times"]]),
                    description=str(row[idx["description"]] or "").strip(),
                    experience_years=_to_int(row[idx["experience_years"]]) if "experience_years" in idx else None,
                    is_demo=_is_active(row[idx["demo_data"]]) if "demo_data" in idx else True,
                ))
            return sorted(doctors, key=lambda d: (d.name, d.doctor_id))
        finally:
            wb.close()

    def get_doctor(self, doctor_id: str) -> Doctor | None:
        return next((d for d in self.find_doctors() if d.doctor_id == doctor_id), None)


def _is_active(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "yes", "1", "y"}


def _to_int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
