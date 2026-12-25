# Vehicle Parking Management System (VPMS)

A full-stack, locally runnable web application for the **Software Requirements Engineering (SRE)** End-Semester Project, synchronized with **`docs/Vehicle_Parking_Management_System_SRS_v0.4.docx`** (`docs/SRS_v0.4_Synchronized.md`), preserving the original baseline **`Vehicle_Parking_Management_System_SRS_Semester_Project.docx` (Version 0.3)** untouched, and tracked against Jira project **`VPMS`** (`VPMS-1`–`VPMS-56`) and Zephyr Essential cycle **`VPMS-R1`**.

---

## 1. Architecture & Technology Stack

- **Frontend (`frontend/`)**: React 19, TypeScript, Vite 6, React Router 7, accessible responsive CSS (`360 px` mobile and `1280 px` desktop, native `<dialog>`, `@container` responsive tables, keyboard focus indicators).
- **Backend (`backend/`)**: FastAPI, Pydantic v2, synchronous SQLAlchemy 2, PyMySQL + Cryptography (RSA), Alembic, Argon2id (`argon2-cffi`), opaque server sessions (`HttpOnly` + `SameSite` cookies), CSRF header verification, 30-minute server-enforced idle timeout immune to background polling.
- **Database**: MySQL 8.0 InnoDB (`utf8mb4_unicode_ci`) with separate development (`vpms_db`) and test (`vpms_test_db`) schemas, scoped to a dedicated least-privilege database user (`vpms_app`).
- **Timezone & Currency Defaults (Configurable Assumptions)**: All timestamps are stored in UTC (`DATETIME(6)`) and displayed/filtered in `Asia/Karachi` (`UTC+05:00`). Charges use `DECIMAL(10,2)` in PKR, billed per started hour (`ceil(elapsed_seconds / 3600) × saved_hourly_rate`, with `0` seconds = `PKR 0.00`). Default immediate reservation hold is `15` minutes (admin-configurable `5–60` minutes).

---

## 2. Fresh-Checkout Setup (Windows PowerShell)

### Prerequisites
- Node.js 24+ & npm 11+ (managed via `fnm` or system install)
- Python 3.15+ (verified with prebuilt binary wheels; Python 3.13/3.14 also supported)
- MySQL Server 8.0 running on `127.0.0.1:3306`

### Step 1 — Provision Dedicated MySQL User & Private `.env`
Run the interactive setup script (reads passwords hidden without echoing secrets):
```powershell
cd "C:\Projects\Vehicle-Parking-Management-System"
.\scripts\setup_mysql_user.ps1
```
*(Or run `scripts/setup_mysql_user.sql` manually as MySQL `root`, copy `.env.example` to `.env`, and fill in `DB_PASSWORD`, `TEST_DB_PASSWORD`, `ADMIN_SEED_PASSWORD`, and `DEMO_SEED_PASSWORD`.)*

### Step 2 — Install Dependencies
```powershell
# Backend virtual environment
python -m venv backend\.venv
.\backend\.venv\Scripts\pip.exe install -r backend\requirements.txt

# Frontend packages
Push-Location frontend
npm ci
Pop-Location
```

### Step 3 — Run Migrations & Seed Demo Data
```powershell
.\scripts\migrate.ps1
.\scripts\migrate.ps1 -TestDb
.\backend\.venv\Scripts\python.exe backend\scripts\seed_demo.py --with-90min-scenario
```

### Step 4 — Start Application Locally
```powershell
.\scripts\start_all.ps1
```
- **Frontend UI:** `http://localhost:5173`
- **Backend Health:** `http://localhost:8000/api/health`
- **OpenAPI Docs:** `http://localhost:8000/api/docs`

### Step 5 — Optional Temporary Remote Access (Cloudflare Quick Tunnel)
Expose your locally running app over a single temporary HTTPS URL without exposing MySQL or disabling auth/CSRF:
```powershell
.\scripts\start-remote-access.ps1
```
Stop remote access cleanly (or re-run `start-remote-access.ps1` to generate a fresh URL):
```powershell
.\scripts\stop-remote-access.ps1
```

---

## 3. Entity Relationship Diagram (14 MySQL InnoDB Tables)

```mermaid
erDiagram
    USERS ||--o{ USER_SESSIONS : has
    USERS ||--o{ VEHICLES : owns
    USERS ||--o{ ATTENDANT_AREAS : assigned
    USERS ||--o{ RESERVATIONS : creates
    USERS ||--o{ NOTIFICATIONS : receives
    PARKING_AREAS ||--o{ PARKING_SLOTS : contains
    PARKING_AREAS ||--o{ PARKING_RATES : versions
    PARKING_AREAS ||--o{ ATTENDANT_AREAS : scopes
    PARKING_SLOTS ||--o{ RESERVATIONS : booked_by
    PARKING_SLOTS ||--o{ PARKING_SESSIONS : occupied_by
    VEHICLES ||--o{ RESERVATIONS : reserves
    VEHICLES ||--o{ PARKING_SESSIONS : parks
    PARKING_RATES ||--o{ PARKING_SESSIONS : snapshots
    RESERVATIONS |o--o| PARKING_SESSIONS : consumed_by
    PARKING_SESSIONS ||--|| PARKING_TICKETS : issues
    PARKING_SESSIONS ||--o| PAYMENTS : settled_by
    VEHICLES ||--o| LIVE_CLAIMS : mutually_exclusive
    PARKING_SLOTS ||--o| LIVE_CLAIMS : mutually_exclusive
```

---

## 4. Core Business & Domain Rules Implemented

- **BR-01 / IR-01 / NFR-03**: Strict server-side RBAC, driver ownership enforcement, and attendant assigned-area verification on every protected route.
- **DR-01 / FR-06**: Plates normalize (`ABC-123` / `abc 123` → `ABC123`) with DB `UNIQUE` constraint; walk-in registration never takes over an existing vehicle.
- **DR-02 / NFR-05 / IR-02**: `live_claims` table enforces mutual exclusion (`UNIQUE(vehicle_id)` and `UNIQUE(slot_id)`) across both reservations and active sessions, paired with consistent row-lock ordering (`parking_areas → parking_slots → vehicles → live_claims`).
- **DR-03 / FR-15–18 / FR-36**: Immediate reservation holds default to 15 minutes (admin-configurable 5–60 min for future bookings), expired atomically before availability/entry checks, on startup recovery, and via periodic sweep.
- **DR-04–06 / FR-24–28 / IR-03–04**: First checkout freezes server timestamp & fee (`Awaiting Payment`) while keeping the slot `Occupied`; repeated checkout is idempotent; full exact Cash, Simulated Digital (unique local reference only — no cards/OTPs/gateways), or Zero-Fee payment atomically completes the session, releases `live_claims`, and emits a deduplicated completion notification.
- **IR-06**: Completed history, tickets, area/slot/rate snapshots, and receipts remain immutable after account/area deactivation or rate/name changes.

---

## 5. REST API Route Summary (`/api`)

| Group | Endpoints |
|---|---|
| **Health** | `GET /api/health` |
| **Auth & Profile** | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`, `PATCH /api/profile`, `POST /api/profile/change-password` |
| **Vehicles (Driver)** | `GET /api/vehicles`, `POST /api/vehicles`, `PATCH /api/vehicles/{id}`, `POST /api/vehicles/{id}/deactivate`, `POST /api/vehicles/{id}/reactivate` |
| **Areas & Availability** | `GET /api/areas`, `GET /api/areas/{id}/slots` |
| **Reservations** | `GET /api/reservations`, `POST /api/reservations`, `GET /api/reservations/{id}`, `POST /api/reservations/{id}/cancel` |
| **Attendant Dashboard, Entry & Lookup** | `GET /api/attendant/dashboard`, `GET /api/attendant/vehicles/lookup`, `POST /api/attendant/vehicles/walk-in`, `POST /api/attendant/entries`, `GET /api/attendant/sessions`, `GET /api/attendant/activity`, `GET /api/sessions/lookup`, `GET /api/sessions/{id}`, `GET /api/tickets/{ref}` |
| **Checkout & Settlement** | `POST /api/sessions/{id}/checkout`, `POST /api/sessions/{id}/payments`, `GET /api/sessions/{id}/receipt` |
| **History & Notices** | `GET /api/driver/history`, `GET /api/notifications`, `POST /api/notifications/{id}/read`, `POST /api/notifications/read-all` |
| **Admin** | `POST/PATCH /api/admin/areas`, `POST /api/admin/areas/{id}/status`, `POST /api/admin/areas/{id}/rate`, `POST /api/admin/areas/{id}/slots`, `PATCH/POST /api/admin/slots/{id}`, `GET /api/admin/users`, `POST /api/admin/attendants`, `PUT /api/admin/attendants/{id}/areas`, `POST /api/admin/users/{id}/status`, `GET/PATCH /api/admin/settings/hold-minutes`, `GET /api/admin/dashboard`, `GET /api/admin/records`, `GET /api/admin/reports`, `GET /api/admin/reports/export.csv` |

---

## 6. Verification & Testing Commands

```powershell
# Backend unit, integration & real MySQL concurrency tests (runs strictly on vpms_test_db)
.\scripts\run_tests.ps1

# Frontend typecheck, Vitest component tests, and production build
Push-Location frontend; npm run typecheck; npm test; npm run build; Pop-Location

# Real Chrome + Edge E2E (all 3 roles + 360px & 1280px responsive check) on vpms_test_db
.\scripts\run_e2e.ps1

# Restart persistence & startup expiry recovery check on vpms_test_db
.\backend\.venv\Scripts\python.exe scripts\verify_restart_persistence.py

# NFR-01 50-user availability load test (run while backend is running on :8000)
.\backend\.venv\Scripts\python.exe scripts\load_test_nfr01.py --url http://127.0.0.1:8000 --users 50 --iterations 2

# NFR-08 Daily Backup & Timed Isolated Restore Drill
.\scripts\backup_db.ps1
.\scripts\restore_drill.ps1
```

---

## 7. Daily Windows Backup Scheduling Instructions (NFR-08)

Per project policy, scheduled tasks are **not** registered automatically. To schedule daily backups at 02:00 AM on Windows Task Scheduler:

1. Open **Task Scheduler** → **Create Basic Task** → Name: `VPMS Daily MySQL Backup`.
2. Trigger: **Daily** at `02:00:00`.
3. Action: **Start a program**:
   - Program/script: `powershell.exe`
   - Add arguments: `-NoProfile -ExecutionPolicy Bypass -File "C:\Projects\Vehicle-Parking-Management-System\scripts\backup_db.ps1"`
   - Start in: `C:\Projects\Vehicle-Parking-Management-System`
4. Verify by running the task once manually and confirming a `.sql` file is created in `backups/`.

---

## 8. Jira & Zephyr Traceability Reference

- **Jira Project Key:** `VPMS`
  - `VPMS-1` to `VPMS-40`: Functional Requirements `FR-01`–`FR-40`
  - `VPMS-41` to `VPMS-48`: Non-Functional Requirements `NFR-01`–`NFR-08`
  - `VPMS-49` to `VPMS-54`: Inverse Requirements `IR-01`–`IR-06`
  - `VPMS-55`: RTM Validation (`docs/RTM.csv`)
  - `VPMS-56`: Change Request Review (see SRS Section 8.3)
- **Zephyr Essential:** All 54 test cases (`TC-01`–`TC-54`) in test cycle **`VPMS-R1`**.

See [docs/Vehicle_Parking_Management_System_SRS_v0.4.docx](Vehicle_Parking_Management_System_SRS_v0.4.docx), [docs/SRS_v0.4_Synchronized.md](SRS_v0.4_Synchronized.md), [docs/ERD.md](ERD.md), [docs/VERIFICATION.md](VERIFICATION.md), [docs/PLAN.md](PLAN.md), [docs/RTM.csv](RTM.csv), [docs/DEMO.md](DEMO.md), [docs/USABILITY_WORKSHEET.md](USABILITY_WORKSHEET.md), and [docs/STATUS.md](STATUS.md).

---

## 9. Known Gaps & Outstanding Manual Checks

1. **NFR-04 / TC-44 (Usability Study):** Requires 5 real first-time drivers and 5 attendants using [docs/USABILITY_WORKSHEET.md](USABILITY_WORKSHEET.md). Status: `Not run`.
2. **NFR-02 Remote HTTPS Deployment Check:** Local development runs over HTTP (`COOKIE_SECURE=false`). For remote deployment, terminate TLS/HTTPS at a reverse proxy (e.g., Nginx/Caddy/IIS) and set `COOKIE_SECURE=true` in `.env`.
3. **SRS Validation & Change Requests (`VPMS-55`, `VPMS-56`):** Formal stakeholder/instructor sign-off and Jira/Zephyr cycle status updates must be recorded manually by the student team.

---

## 10. Change Log

- **v1.1.0 (2026-12-25):** Master Project Completion — added dedicated **Parking Attendant Dashboard** (`/attendant`), **Attendant Profile** (`/attendant/profile`), and `GET /api/attendant/dashboard`; closed `TC-49` driver-to-admin API gap (`44/44` backend pytest, `6/6` Vitest, Chrome E2E across all 3 roles + `360px`/`1280px`); authored plain-English synchronized **SRS v0.4** (`docs/SRS_v0.4_Synchronized.md` & `docs/Vehicle_Parking_Management_System_SRS_v0.4.docx`) with 12 verified diagrams (`docs/diagrams/`), `docs/ERD.md`, and `docs/VERIFICATION.md` while preserving SRS v0.3 untouched.
- **v1.0.0 (2026-12-25):** Initial complete implementation across Stages 1–6 — 14-table MySQL 8 InnoDB schema, Alembic migrations, FastAPI modular backend, React 19 + TypeScript responsive frontend, 40 backend pytest tests (including multi-threaded MySQL concurrency), 4 Vitest component tests, Chrome E2E verification, 50-user NFR-01 load test, restart persistence check, and timed NFR-08 backup/restore drill.
