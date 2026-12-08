# Patient Triage Chatbot

A beginner-friendly triage chatbot built with **FastAPI + SQLite** (backend) and **React 18 + Vite** (frontend).

A patient enters their ID, age, gender, symptoms, number of days and existing conditions. The bot recommends one of:

| Route | What happens | Doctor source |
|---|---|---|
| **EMERGENCY** | Red banner with emergency instructions | **None** (no lookup) |
| **GENERAL PHYSICIAN** | Lists **all** available GPs and offers booking | `backend/data/gp_doctors.xlsx` **only** |
| **SPECIALIST** | Lists **all** available doctors of the matched specialty and offers booking | SQLite `specialists` table **only** |

The result shows a **Recommended Doctors** section with one card per doctor (initials, qualification, specialty, experience, description, days, time slots). The patient picks a doctor and a slot, clicks **Book Appointment**, then **Confirm Appointment**. Nothing is booked before confirmation.

> All doctors in this project are **demo data** for development, not real medical providers. Each card shows a "Demo" badge.

> ⚠ **Medical disclaimer:** this is not a medical diagnosis system. It gives general triage guidance only. Every response includes this disclaimer.

## Architecture

```
React (PatientForm → ChatWindow → ResultCard / EmergencyBanner / ConfirmAppointmentButton, LogsPage)
   │  fetch  /api/*   (Vite dev proxy → :8000; no keys in the browser)
   ▼
FastAPI  main.py
   ├─ router.py ──► symptom_analyzer.py (rules, default)
   │            └─► llm_router.py (optional OpenAI, validated, falls back to rules)
   ├─ dispatcher.py  ── ONE source per request ──┬─► doctor_sources/excel_gp.py        (GP)
   │                                             └─► doctor_sources/sqlite_specialist.py (SPECIALIST)
   ├─ appointments.py   UNIQUE(doctor_id, slot) prevents double booking
   └─ logging_service.py  every request (also invalid ones) → triage_logs
```

**One-doctor-source rule:** the dispatcher calls exactly one service per request and returns every active doctor from it who still has a free slot, sorted by name. Inactive doctors and fully booked doctors are left out. If no doctor is available it returns a **referral**; it never searches the other source. Tests prove this with spies on both services.

**Analysis order (rules).** The analyzer reads the symptoms, existing conditions, age and days suffering.

1. **EMERGENCY:** life-threatening warning signs in the symptoms (severe chest pain, breathing difficulty, stroke signs, unconsciousness, heavy bleeding, seizures). It always wins and no doctor is looked up.
2. **SPECIALIST:** a child under 14 goes to Pediatrics. Otherwise the department with the best score from `backend/condition_mapping.py` is chosen. Named diseases (cancer, HIV, diabetes and so on) and department-specific symptoms count, whether they appear in the symptoms or the existing conditions.
3. **GENERAL PHYSICIAN:** mild, common or unclear symptoms with no specialist signs. If they have lasted 14 days or more, the priority is raised to MEDIUM.

Scoring: a disease named in the symptoms scores 3, a department-specific symptom 2, a disease in the existing conditions 2, and a symptom-type entry in the existing conditions 1. A tie goes to the department named in today's symptoms, then to the more serious department. Longer phrases win over shorter ones, so "skin cancer" counts as Oncology and not Dermatology. Simple negation is handled, so "no history of cancer" is ignored. The response lists the matched context, for example `HIV/AIDS (existing condition)`, and never claims a diagnosis.

**Changing the mapping:** add or edit a `ConditionRule` in `backend/condition_mapping.py`. No other file needs to change. Every department in `SPECIALIST_TITLES` needs at least one seeded doctor, and a test checks this.

If OpenAI is enabled, an emergency keyword found by the rules always overrides the LLM.

## Project structure

```
patient-triage-chatbot/
├── backend/
│   ├── main.py               FastAPI app and endpoints
│   ├── config.py             .env loading (creates .env if missing, never overwrites)
│   ├── .env / .env.example
│   ├── requirements.txt
│   ├── database.py           engine, session, table creation, upgrade of old DBs, seeding
│   ├── seed_data.py          DEMO specialists (3+ per specialty, 17 specialties)
│   ├── models.py             Specialist, Appointment, TriageLog
│   ├── schemas.py            Pydantic request/response models, disclaimer
│   ├── condition_mapping.py  disease/symptom → specialist mapping (edit here)
│   ├── symptom_analyzer.py   rule-based analysis of symptoms + existing conditions
│   ├── router.py             chooses rules or OpenAI, with fallback
│   ├── llm_router.py         optional OpenAI router (JSON validation)
│   ├── dispatcher.py         one-source-per-request doctor dispatcher
│   ├── appointments.py       booking service
│   ├── logging_service.py    request logs
│   ├── doctor_sources/       excel_gp.py, sqlite_specialist.py
│   ├── data/                 gp_doctors.xlsx (+ create_gp_excel.py to regenerate)
│   └── tests/                pytest suite
├── frontend/
│   ├── src/components/       PatientForm, ChatWindow, ResultCard, DoctorCard, EmergencyBanner,
│   │                         ConfirmAppointmentButton, LogsPage
│   ├── src/__tests__/        Vitest + Testing Library
│   ├── src/App.jsx, main.jsx, api.js, styles.css
│   ├── package.json, vite.config.js, index.html   (no package-lock.json: npm creates one for your OS)
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Setup

Requirements: Python 3.11+, Node.js 20.19+ or 22.12+ (needed by Vite 8).

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

On every start the app creates any missing tables, adds any new columns, and adds any demo specialist that is not yet in `patient_triage.db`. Existing rows are never duplicated, so a database from an older version is upgraded automatically. API docs: http://localhost:8000/docs

### Frontend

```bash
cd frontend
npm install
npm run dev
```

> **Windows note:** no `package-lock.json` ships with the project, so `npm install` picks the native build tools for your OS. If you copied in an old lock file or `node_modules` from another machine and see a `rolldown` binding error, delete both and run `npm install` again.

Open http://localhost:5173. The Vite dev server proxies `/api` and `/health` to the backend on port 8000.

### Check you are running the latest version

The page header shows `App v1.2.0 · Backend v1.2.0`, and http://localhost:8000/health returns `"version": "1.2.0"`. If either shows an older version or nothing:

1. Stop both servers (Ctrl+C in each terminal).
2. Extract the new zip into a **new, empty folder**. Don't extract it over the old one.
3. Copy your own `backend/.env` into the new `backend/` folder if you have a real key in it.
4. Backend: create a fresh venv, run `pip install -r requirements.txt`, then `uvicorn main:app --reload --port 8000`.
5. Frontend: run `npm install`, then `npm run dev`. Hard-refresh the browser with Ctrl+Shift+R.

### Docker (optional)

```bash
docker compose up
```

## Configuration (`backend/.env`)

```
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o-mini
LLM_ENABLED=false
DATABASE_URL=sqlite:///./patient_triage.db
```

* If `backend/.env` is missing it is created from these placeholders. An existing `.env` is **never overwritten**, so you can drop in your own file.
* **OpenAI is optional.** It is used only when `LLM_ENABLED=true` **and** a real key is set. Otherwise the rule-based analyzer is used.
* To enable it: put your key in `backend/.env`, set `LLM_ENABLED=true`, restart the backend. `/health` shows `"llm_enabled": true`.
* The key stays in the backend. It is never sent to the frontend, written to logs or returned in API responses. `.env` is in `.gitignore`.
* The LLM only classifies symptoms (priority, route, specialty, reason). It never sees doctor data or patient IDs and cannot book appointments. Invalid JSON, unknown routes/specialties or API errors fall back to the rules.

## API endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/chat` | Analyze symptoms and recommend a doctor |
| `POST` | `/api/appointments` | Confirm a booking for the recommended doctor and slot |
| `GET` | `/api/logs?limit=100` | Patient request history, newest first |
| `GET` | `/health` | Backend status |

`POST /api/chat` body:

```json
{
  "patient_id": "P1001",
  "age": 34,
  "gender": "female",
  "symptoms": "itchy skin rash on arms",
  "days_suffering": 4,
  "existing_conditions": "asthma"
}
```

Response (shortened). `doctors` lists every matching doctor, each with their own free `available_slots`:

```json
{
  "log_id": 12, "outcome": "DOCTOR_FOUND", "priority": "MEDIUM", "route": "SPECIALIST",
  "submitted_symptoms": "itchy skin rash on arms", "existing_conditions": "asthma",
  "detected_conditions": ["Skin symptom (mentioned in symptoms)", "Asthma (existing condition)"],
  "specialty": "Dermatology", "specialist_title": "Dermatologist",
  "reason": "Based on Skin symptom (mentioned in symptoms), a Dermatologist (Dermatology) is the most suitable doctor. This is a routing suggestion, not a diagnosis.",
  "emergency": false, "emergency_instructions": [],
  "doctors": [
    {"doctor_id": "SP023", "name": "Dr. Farhan Ali", "specialist_title": "Dermatologist",
     "qualification": "DNB Dermatology", "experience_years": 5, "available_days": ["Wed", "Sat"],
     "slot_times": ["11:00", "12:00"], "available_slots": ["Wed 11:00", "Wed 12:00", "Sat 11:00", "Sat 12:00"],
     "description": "Hair loss, pigmentation and mole checks.", "is_demo": true},
    "... 2 more dermatologists ..."
  ],
  "doctor_source": "sqlite_specialist",
  "referral": null, "next_steps": ["..."], "disclaimer": "This chatbot is not a medical diagnosis system..."
}
```

`POST /api/appointments` body: `{"log_id": 12, "doctor_id": "SP003", "slot": "Mon 10:00"}`. `doctor_id` can be any doctor from that response's `doctors` list.
Returns `201` on success, `409` if the slot is already booked, `400` if the slot doesn't belong to that doctor, and `404` if that doctor wasn't recommended for the request (for example an emergency, or a doctor from another specialty).

`outcome` is `EMERGENCY`, `DOCTOR_FOUND` or `REFER`. `REFER` means the matching specialist, or every GP, is unavailable. The response then has a `referral` text and referral steps, and the other doctor source is never searched.

Invalid input returns `422` with a list of field errors, and is stored in the logs with status `invalid_input`.

## Running tests

```bash
cd backend && python -m pytest -q        # 179 tests
cd frontend && npm test                  # 13 tests
```

Backend tests cover 51 disease and condition routing cases (including Cancer + HIV → Oncologist, and fever + existing HIV → Infectious Disease Specialist), 33 symptom examples plus edge cases, emergency / GP / specialist routing, source isolation (spies prove emergency touches no source, GP never touches SQLite, specialist never touches Excel), missing-doctor referral, double-booking prevention, invalid input logging, and invalid OpenAI JSON fallback. Multiple-doctor tests check that full GP and specialist lists are returned, that only the matching specialty appears, that inactive doctors are excluded, that any recommended doctor can be selected and booked, double booking, and that a version 1.0 database is upgraded. Frontend tests cover form validation, the emergency banner, one card per doctor, select-then-confirm booking, the 409 "already booked" message and REFER.

## Sample data

* **GPs (Excel, demo):** GP001 to GP008. Seven are active. GP005 is `active = FALSE` and is never shown. Columns: `doctor_id, name, qualification, available_days, slot_times, description, active, experience_years, demo_data`. Regenerate with `python data/create_gp_excel.py`.
* **Specialists (SQLite, demo):** 55 rows in `backend/seed_data.py`, with at least 3 active doctors in each of the 17 departments (Cardiology has 5 and Oncology 4). SP055 is inactive, to show that inactive doctors are filtered out.
