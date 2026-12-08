"""Doctor Dispatcher: enforces ONE doctor data source per request.

    EMERGENCY          -> no doctor lookup at all
    GENERAL_PHYSICIAN  -> Excel GP service ONLY
    SPECIALIST         -> SQLite specialist service ONLY

If the chosen source has no available doctor, we return a referral.
We NEVER search the other source as a fallback.
"""
from collections.abc import Callable
from dataclasses import dataclass, field

from doctor_sources import EXCEL_GP_SOURCE, SQLITE_SPECIALIST_SOURCE, Doctor
from doctor_sources.excel_gp import ExcelGPService
from doctor_sources.sqlite_specialist import SQLiteSpecialistService
from condition_mapping import SPECIALIST_TITLES, with_article
from schemas import AnalysisResult

EMERGENCY_INSTRUCTIONS = [
    "Call your local emergency number (for example 112, 911 or 108) right now.",
    "Do not drive yourself. Ask someone to take you or wait for an ambulance.",
    "Stay with someone and keep your phone nearby.",
    "If the person is unconscious and not breathing normally, start CPR if trained.",
    "Bring a list of your medicines and existing health conditions if you can.",
]


@dataclass
class RecommendedDoctor:
    doctor: Doctor
    available_slots: list[str]       # this doctor's slots that are not booked yet


@dataclass
class DispatchResult:
    status: str                      # "emergency" | "doctor_found" | "refer"
    doctors: list[RecommendedDoctor] = field(default_factory=list)
    source: str | None = None        # which single source was used (None for emergency)
    referral: str | None = None
    next_steps: list[str] = field(default_factory=list)
    emergency_instructions: list[str] = field(default_factory=list)


class DoctorDispatcher:
    def __init__(
        self,
        gp_service: ExcelGPService,
        specialist_service: SQLiteSpecialistService,
        booked_slots: Callable[[str], set[str]] = lambda doctor_id: set(),
    ):
        self.gp_service = gp_service
        self.specialist_service = specialist_service
        self.booked_slots = booked_slots  # reads the appointments table, not a doctor source

    def dispatch(self, analysis: AnalysisResult) -> DispatchResult:
        if analysis.route == "EMERGENCY":
            return DispatchResult(
                status="emergency",
                emergency_instructions=EMERGENCY_INSTRUCTIONS,
                next_steps=["Follow the emergency instructions above immediately."],
            )
        if analysis.route == "GENERAL_PHYSICIAN":
            candidates = self.gp_service.find_doctors()
            return self._pick(candidates, EXCEL_GP_SOURCE, "general physician")
        if analysis.route == "SPECIALIST":
            candidates = self.specialist_service.find_doctors(analysis.specialty or "")
            title = SPECIALIST_TITLES.get(analysis.specialty or "", f"{analysis.specialty} specialist")
            return self._pick(candidates, SQLITE_SPECIALIST_SOURCE, title)
        raise ValueError(f"Unknown route: {analysis.route}")

    def _pick(self, candidates: list[Doctor], source: str, label: str) -> DispatchResult:
        """Return EVERY candidate that still has at least one free slot (order kept)."""
        recommended = []
        for doctor in candidates:
            booked = self.booked_slots(doctor.doctor_id)
            free = [s for s in doctor.all_slots if s not in booked]
            if free:
                recommended.append(RecommendedDoctor(doctor=doctor, available_slots=free))
        if recommended:
            return DispatchResult(
                status="doctor_found", doctors=recommended, source=source,
                next_steps=[
                    "Compare the recommended doctors below.",
                    "Pick a doctor and choose a time slot that suits you.",
                    "Click 'Book Appointment', check the details, then confirm.",
                    "Arrive 15 minutes early with your ID, reports and list of medicines.",
                    "If symptoms get worse before your visit, seek urgent care.",
                ],
            )
        return DispatchResult(
            status="refer", source=source,
            referral=(f"REFER: No {label} is available in our clinic right now. Please ask the clinic "
                      f"reception or your local hospital for a referral to {with_article(label)}."),
            next_steps=[
                f"Call the clinic reception and ask for a referral letter to {with_article(label)}.",
                "Bring your previous medical reports and a list of your medicines.",
                "Keep a note of your symptoms and how long you have had them.",
                "If symptoms get worse, seek urgent care.",
            ],
        )
