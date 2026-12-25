# Vehicle-Parking-Management-System
Full-stack vehicle parking management system built with React, TypeScript, FastAPI and MySQL, featuring real-time availability, reservations, ticketing, automated fee calculation and role-based access control.
# Vehicle Parking Management System (VPMS)

VPMS lets drivers compare parking rates and hold a space before they arrive. Attendants use the same booking to check the vehicle in, calculate the fee and issue a receipt. Administrators can track occupancy and revenue across parking areas.

[Quick start](#quick-start) | [Demo accounts](#demo-accounts) | [Testing](#testing) | [Requirements matrix](docs/RTM.csv)

![Silver coupe in a green parking bay, from the VPMS landing page](frontend/src/pages/lot.webp)

## What you can do

The public homepage explains how reservations work and links to driver registration and sign-in. Signed-in users can open their dashboard directly.

| Role | What the user can do |
| --- | --- |
| Driver | Register cars and motorcycles, search by location, reserve or cancel a slot, review receipts and notifications |
| Attendant | View the attendant dashboard, manage your profile, handle reservations and walk-ins in assigned areas, issue tickets, check out vehicles and record payments |
| Administrator | Configure areas, slots, rates and staff assignments, review occupancy and filter revenue reports |

## How a parking session works

```mermaid
stateDiagram-v2
    Available --> Reserved: Driver requests a hold
    Reserved --> Available: Cancel or expire
    Reserved --> Occupied: Matching vehicle checks in
    Available --> Occupied: Walk-in checks in
    Occupied --> AwaitingPayment: Freeze checkout time
    AwaitingPayment --> Available: Full payment recorded
    note right of AwaitingPayment
        The slot remains occupied.
    end note
```

The default hold lasts 15 minutes. A vehicle and a slot can each have only one live claim. Transactions protect against two drivers reserving the same slot at once.

**Billing example** A car enters at 10:00 and checks out at 11:30. At PKR 100 per started hour, the charge is PKR 200. The system uses the rate saved at entry, even if the administrator changes the rate during the stay. A zero-duration stay costs zero. Payment options are cash and simulated digital settlement.

## Technology

| Layer | Tools |
| --- | --- |
| Web interface | React 19, TypeScript, React Router 7, Vite 6, responsive CSS |
| REST API | Python, FastAPI, Pydantic, SQLAlchemy |
| Storage | MySQL 8, InnoDB, PyMySQL, Alembic migrations |
| Authentication | Argon2id password hashing, server-side sessions, HTTP-only cookies, CSRF checks |
| Verification | pytest, Vitest, TypeScript, Jira and Zephyr |

## Quick start

Use Windows PowerShell from the repository root. The project was tested with Python 3.15, Node.js 24, npm 11 and MySQL 8.0. Start MySQL first and make sure its command-line tools are available.

### 1. Configure local credentials

```powershell
.\scripts\setup_mysql_user.ps1
```

The helper sets up the local application user and writes `.env`. Review the script first if you already have databases named `vpms_db` or `vpms_test_db`. For manual setup, use [the SQL template](scripts/setup_mysql_user.sql) and copy [.env.example](.env.example) to `.env`. Replace all password placeholders privately. Keep test and development databases separate.

### 2. Install dependencies and initialize a fresh database

```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Push-Location frontend
npm ci
Pop-Location
.\scripts\migrate.ps1
.\scripts\migrate.ps1 -TestDb
.\backend\.venv\Scripts\python.exe backend\scripts\seed_demo.py --with-90min-scenario
```

### 3. Start both services

```powershell
.\scripts\start_all.ps1
```

Open [the application](http://localhost:5173), [API health](http://localhost:8000/api/health) or [Swagger UI](http://localhost:8000/api/docs). Close the two server processes with Ctrl+C when finished.

### 4. Optional Temporary Remote Access (Cloudflare Quick Tunnel)
Use demo data only. The script prints a temporary public HTTPS link. Share it privately and stop the tunnel after the demo.

```powershell
.\scripts\start-remote-access.ps1
```
Stop remote access cleanly (or re-run `start-remote-access.ps1` to generate a fresh URL):
```powershell
.\scripts\stop-remote-access.ps1
```

---

## Demo accounts

| Role | Seeded email | Password variable in local `.env` |
| --- | --- | --- |
| Driver | `driver1@vpms.local` or `driver2@vpms.local` | `DEMO_SEED_PASSWORD` |
| Attendant | `attendant@vpms.local` | `DEMO_SEED_PASSWORD` |
| Administrator | `admin@vpms.local` by default | `ADMIN_SEED_PASSWORD` |

Use the passwords you chose during setup. Keep `.env`, database dumps and real user records out of Git.

### Try a reservation on a fresh database

1. Sign in as `driver1@vpms.local`, choose **ABC-123**, search for **Central** and reserve A-01 if available.
2. Log out and sign in as `attendant@vpms.local`. Look up **ABC123** and issue the ticket. Check out the pre-seeded **XYZ789** on A-04 soon after seeding to see the two-hour fee.
3. Sign in as `admin@vpms.local` and compare paid revenue with the receipt. Reports use Asia/Karachi time.

## Testing

Run these checks from the project root after migrating the separate test database. The backend suite uses `vpms_test_db`. Keep it separate from any database containing records you need.

```powershell
.\scripts\run_tests.ps1
Push-Location frontend
npm run typecheck
npm test
npm run build
Pop-Location
```

## Requirements and documentation

- [SRS v0.4](docs/Vehicle_Parking_Management_System_SRS_v0.4.docx) · [Markdown version](docs/SRS_v0.4_Synchronized.md) · [ERD](docs/ERD.md)
- [Project status](docs/STATUS.md) · [Detailed setup, API and change log](docs/PROJECT_GUIDE.md)

This Software Requirements Engineering semester project uses [a traceability matrix](docs/RTM.csv) to connect requirements with implementation and acceptance tests. The matrix includes Jira issue references and Zephyr test cases for cycle `VPMS-R1`.

- [Backend](backend/README.md) — API structure, migrations and database checks
- [Frontend](frontend/README.md) — development, type checks, browser tests and builds
- [Architecture and requirements](docs/PLAN.md) — use cases, data model and implementation stages
- [Verification](docs/VERIFICATION.md) — test results, pending checks and traceability
- [Demo](docs/DEMO.md) — role-by-role presentation guide

The default settings are for local development. Remote deployments require HTTPS, secure cookies and private credentials. This project does not process real digital payments.
