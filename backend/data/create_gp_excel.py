"""Create data/gp_doctors.xlsx with DEMO general physicians (7 active, 1 inactive).

Run:  python data/create_gp_excel.py
"""
from pathlib import Path

from openpyxl import Workbook

COLUMNS = ["doctor_id", "name", "qualification", "available_days", "slot_times", "description",
           "active", "experience_years", "demo_data"]
# DEMO DATA: sample doctors for development, not real medical providers.
ROWS = [
    ["GP001", "Dr. Ravi Kumar", "MBBS, MD (General Medicine)", "Mon,Tue,Wed", "09:00,09:30,10:00,10:30",
     "Fever, cold, cough and general health check-ups.", True, 15, True],
    ["GP002", "Dr. Lakshmi Pillai", "MBBS", "Mon,Thu,Fri", "11:00,11:30,12:00",
     "Family medicine and routine consultations.", True, 9, True],
    ["GP003", "Dr. Suresh Babu", "MBBS, DNB (Family Medicine)", "Tue,Sat", "14:00,14:30,15:00",
     "Chronic condition follow-ups such as diabetes and thyroid.", True, 12, True],
    ["GP004", "Dr. Fatima Sheikh", "MBBS, MD (General Medicine)", "Wed,Fri", "16:00,16:30,17:00",
     "Women's health and general consultations.", True, 8, True],
    ["GP005", "Dr. John Mathew", "MBBS", "Sat", "10:00,10:30",
     "Weekend clinic (currently on leave).", False, 20, True],
    ["GP006", "Dr. Priya Sharma", "MBBS", "Mon,Wed,Fri", "14:00,14:30,15:00",
     "General consultations and minor illnesses.", True, 6, True],
    ["GP007", "Dr. Arjun Reddy", "MBBS, General Medicine", "Tue,Thu", "09:00,09:30,10:00",
     "Fever, infections and health check-ups.", True, 10, True],
    ["GP008", "Dr. Sneha Rao", "MBBS, MD", "Thu,Sat", "11:00,11:30,12:00",
     "Adult general medicine and preventive care.", True, 7, True],
]


def create(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "gp_doctors"
    ws.append(COLUMNS)
    for row in ROWS:
        ws.append(row)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "gp_doctors.xlsx"
    create(out)
    print(f"Created {out}")
