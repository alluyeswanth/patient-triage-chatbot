"""FastAPI application: Patient Triage Chatbot backend.

Endpoints
    POST /api/chat          analyze symptoms and recommend a doctor
    POST /api/appointments  confirm a booking for the recommended doctor
    GET  /api/logs          patient request history
    GET  /health            backend status
"""
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

import appointments
import logging_service
from condition_mapping import SPECIALIST_TITLES
from config import APP_VERSION, get_settings
from database import SessionLocal, get_db, init_db
from dispatcher import DoctorDispatcher
from doctor_sources import EXCEL_GP_SOURCE, SQLITE_SPECIALIST_SOURCE
from doctor_sources.excel_gp import ExcelGPService
from doctor_sources.sqlite_specialist import SQLiteSpecialistService
from router import route_patient
from schemas import (AppointmentRequest, AppointmentResponse, ChatRequest, ChatResponse,
                     DoctorOut, LogOut)

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("triage.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    settings = get_settings()
    logger.info("Startup: analyzer=%s", "openai+rules" if settings.llm_usable else "rules only")
    yield


app = FastAPI(title="Patient Triage Chatbot", version=APP_VERSION, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


# ---------- dependencies (overridable in tests) ----------
def get_gp_service() -> ExcelGPService:
    return ExcelGPService()


def get_dispatcher(db: Session = Depends(get_db),
                   gp_service: ExcelGPService = Depends(get_gp_service)) -> DoctorDispatcher:
    return DoctorDispatcher(
        gp_service=gp_service,
        specialist_service=SQLiteSpecialistService(db),
        booked_slots=lambda doctor_id: appointments.get_booked_slots(db, doctor_id),
    )


# ---------- error handling ----------
@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    errors = [
        {"field": ".".join(str(p) for p in e["loc"][1:]) or "body", "message": e["msg"]}
        for e in exc.errors()
    ]
    if request.url.path == "/api/chat":
        body = exc.body if isinstance(exc.body, dict) else {}
        pid = body.get("patient_id")
        db = SessionLocal()
        try:
            logging_service.create_log(
                db, status="invalid_input",
                patient_id=str(pid)[:64] if pid is not None else None,
                symptoms=str(body.get("symptoms"))[:1000] if body.get("symptoms") else None,
                error="; ".join(f"{e['field']}: {e['message']}" for e in errors)[:1000],
            )
        finally:
            db.close()
    return JSONResponse(status_code=422, content={"detail": "Invalid input", "errors": errors})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error. Please try again."})


# ---------- endpoints ----------
@app.get("/health")
def health():
    return {"status": "ok", "version": APP_VERSION, "llm_enabled": get_settings().llm_usable}


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest, db: Session = Depends(get_db),
         dispatcher: DoctorDispatcher = Depends(get_dispatcher)):
    analysis = route_patient(req)
    result = dispatcher.dispatch(analysis)
    recs = result.doctors

    log = logging_service.create_log(
        db,
        patient_id=req.patient_id, age=req.age, gender=req.gender, symptoms=req.symptoms,
        days_suffering=req.days_suffering, existing_conditions=req.existing_conditions,
        priority=analysis.priority, route=analysis.route, specialty=analysis.specialty,
        reason=analysis.reason, analyzer=analysis.analyzer, doctor_source=result.source,
        recommended_doctor_ids=",".join(r.doctor.doctor_id for r in recs) or None,
        recommended_doctor_names=", ".join(r.doctor.name for r in recs) or None,
        status=result.status,
    )

    title = analysis.specialist_title or "doctor"
    if result.status == "emergency":
        message = "EMERGENCY: Your symptoms may be life-threatening. Get emergency help now."
    elif recs:
        plural = "s" if len(recs) > 1 else ""
        message = f"We found {len(recs)} available {title}{plural} for you. Choose one below."
    else:
        message = f"REFER: No {title} is available right now."

    outcome = {"emergency": "EMERGENCY", "doctor_found": "DOCTOR_FOUND"}.get(result.status, "REFER")
    return ChatResponse(
        log_id=log.id, message=message, outcome=outcome,
        submitted_symptoms=req.symptoms, existing_conditions=req.existing_conditions,
        detected_conditions=analysis.detected_conditions,
        priority=analysis.priority, route=analysis.route,
        specialty=analysis.specialty, specialist_title=analysis.specialist_title,
        reason=analysis.reason, analyzer=analysis.analyzer,
        emergency=result.status == "emergency",
        emergency_instructions=result.emergency_instructions,
        doctors=[_doctor_out(r.doctor, r.available_slots) for r in recs],
        doctor_source=result.source, referral=result.referral, next_steps=result.next_steps,
    )


def _doctor_out(doctor, free_slots: list[str]) -> DoctorOut:
    return DoctorOut(
        doctor_id=doctor.doctor_id, name=doctor.name, qualification=doctor.qualification,
        specialty=doctor.specialty,
        specialist_title=SPECIALIST_TITLES.get(doctor.specialty, doctor.specialty),
        experience_years=doctor.experience_years, available_days=doctor.available_days,
        slot_times=doctor.slot_times, available_slots=free_slots,
        description=doctor.description, is_demo=doctor.is_demo,
    )


@app.post("/api/appointments", response_model=AppointmentResponse, status_code=201)
def confirm_appointment(req: AppointmentRequest, db: Session = Depends(get_db),
                        gp_service: ExcelGPService = Depends(get_gp_service)):
    log = logging_service.get_log(db, req.log_id)
    recommended = (log.recommended_doctor_ids or "").split(",") if log else []
    if log is None or log.status != "doctor_found" or req.doctor_id not in recommended:
        raise HTTPException(404, "This doctor was not recommended for this request.")

    # Look up the doctor again in the SAME single source used for the recommendation.
    if log.doctor_source == EXCEL_GP_SOURCE:
        doctor = gp_service.get_doctor(req.doctor_id)
    elif log.doctor_source == SQLITE_SPECIALIST_SOURCE:
        doctor = SQLiteSpecialistService(db).get_doctor(req.doctor_id)
    else:
        doctor = None
    if doctor is None:
        raise HTTPException(404, "Doctor is no longer available.")
    if req.slot not in doctor.all_slots:
        raise HTTPException(400, "Invalid slot for this doctor.")

    try:
        appt = appointments.book_appointment(
            db, log_id=log.id, patient_id=log.patient_id, doctor_id=doctor.doctor_id,
            doctor_name=doctor.name, doctor_source=log.doctor_source, slot=req.slot,
        )
    except appointments.SlotAlreadyBookedError as exc:
        raise HTTPException(409, f"{exc} Please choose another slot.") from None

    logging_service.record_booking(db, log, doctor.doctor_id, doctor.name)

    return AppointmentResponse(
        appointment_id=appt.id, patient_id=appt.patient_id, doctor_id=appt.doctor_id,
        doctor_name=appt.doctor_name, slot=appt.slot,
        message=f"Appointment confirmed with {appt.doctor_name} on {appt.slot}.",
    )


@app.get("/api/logs", response_model=list[LogOut])
def get_logs(limit: int = Query(100, ge=1, le=500), db: Session = Depends(get_db)):
    return jsonable_encoder(logging_service.list_logs(db, limit))
