# Vehicle Parking Management System (VPMS) — Implementation Plan

**Project:** Vehicle Parking Management System (SRE End-Semester Project)  
**Original Baseline SRS (Preserved Untouched):** `Vehicle_Parking_Management_System_SRS_Semester_Project.docx` (Version 0.3)  
**Synchronized SRS & ERD:** `docs/SRS_v0.4_Synchronized.md`, `docs/Vehicle_Parking_Management_System_SRS_v0.4.docx`, and `docs/ERD.md`  
**Architecture:** Modular Monolith — React + TypeScript + Vite (`frontend/`) + FastAPI + SQLAlchemy 2 + Alembic + MySQL 8 InnoDB (`backend/`)

---

## 1. Environment Audit Summary

| Component | Detected Version / Location | Status |
|---|---|---|
| OS | Windows (PowerShell 5.1) | Ready |
| Python | 3.15.2 (default), 3.14.3 also installed | Verified in `backend/.venv` |
| Node.js | v24.24.0 (via `fnm`) | Ready |
| npm | 11.21.3 (via `fnm`) | Ready |
| MySQL Server | 8.0.45 (`127.0.0.1:3306` listening) | Ready (awaiting user credentials in `.env`) |
| Git | 2.56.0.windows.4 | Ready (workspace not yet initialized as git repo) |
| Ports 5173 / 8000 | Free | Ready |

---

## 2. Actors & Role Permissions

| Actor | Role Code | Capabilities | Hard Restrictions (IR-01 / FR-04 / NFR-03) |
|---|---|---|---|
| **Driver** | `driver` | Self-register; login/logout; edit own name/phone & password; register/edit/deactivate own vehicles; search active areas & view availability/rates; reserve compatible available slot; view/cancel own confirmed reservation; view own active ticket/session, receipts & parking history; view & mark-read own notifications. | Cannot self-assign admin/attendant role; cannot view or mutate another driver's vehicles, reservations, tickets, receipts, or notifications; cannot access attendant or admin endpoints/pages. |
| **Parking Attendant** | `attendant` | Provisioned by admin with assigned active area(s); login/logout; dedicated Attendant Dashboard (`/attendant`) and Attendant Profile (`/attendant/profile`) showing name, email, phone, role, status, assigned areas, and secure password change; view live slot grid & counts for assigned areas; lookup vehicle by plate or register walk-in; verify confirmed unexpired reservation; process reserved or walk-in entry and issue unique ticket; retrieve permitted active sessions/tickets; freeze first checkout; record full cash/simulated-digital/zero-fee payment and view receipt; view own activity in assigned areas. | Restricted strictly to currently assigned active areas (checked on every request); cannot hijack an existing vehicle when registering walk-in; cannot edit rates/areas/slots/accounts; cannot view unassigned areas or other attendants' activity; cannot access admin endpoints/pages. |
| **Administrator** | `admin` | Seeded securely via `.env`; login/logout; change own password; create/edit/activate/deactivate parking areas and slots; set nonnegative hourly rates; create/manage attendants and area assignments; view/deactivate/reactivate eligible drivers; configure reservation hold duration (5–60 min); view dashboard totals & daily paid revenue; search/filter all bookings, sessions, payments; generate on-screen reports (+ optional CSV export). | Cannot deactivate areas/slots/drivers with live bookings or sessions; cannot delete completed history or alter historical fees/tickets/receipts. |

---

## 3. Use Cases (UC-01 through UC-16)

Mapped directly from SRS Figures 1A, 1B, 1C and Section 7 RTM:

| UC ID | Use Case | Primary Actor(s) | Core Requirements |
|---|---|---|---|
| UC-01 | Authenticate (Register, Login, Logout, Idle Timeout) | Driver, Attendant, Admin | FR-01–04, NFR-02, NFR-04, IR-01 |
| UC-02 | Manage Profile / Change Own Password | Driver, Attendant, Admin | FR-05 |
| UC-03 | Manage / Register / Find Vehicle | Driver, Attendant | FR-06, FR-07, DR-01, DR-02 |
| UC-04 | Manage Areas and Slots | Admin | FR-08–11, DR-01, DR-02, IR-06 |
| UC-05 | Configure Hourly Rate | Admin | FR-12, DR-05, IR-06 |
| UC-06 | Find Parking / View Live Availability | Driver, Attendant, Admin | FR-13, FR-14, NFR-01, NFR-07, IR-05 |
| UC-07 | Manage Immediate Reservation | Driver, System | FR-15–18, DR-02, DR-03, NFR-05, IR-02 |
| UC-08 | Process Vehicle Entry & Issue Ticket | Attendant, System | FR-19–22, DR-02–05, NFR-05, IR-02, IR-05 |
| UC-09 | Retrieve Active Session / Ticket | Driver, Attendant | FR-23, DR-04, IR-01 |
| UC-10 | Checkout, Fee Calculation & Payment | Attendant, System | FR-24–28, DR-04–06, NFR-04, NFR-05, IR-03, IR-04 |
| UC-11 | View History, Activity & Receipt | Driver, Attendant, Admin | FR-29, FR-30, DR-06, IR-06 |
| UC-12 | In-App Notifications | Driver, System | FR-31, FR-32, SR-04, IR-05 |
| UC-13 | Manage Accounts & System Settings | Admin | FR-33–36, DR-02, DR-03, IR-06 |
| UC-14 | Monitor Dashboard & Filter Records | Admin | FR-37, FR-38, BR-02, BR-05 |
| UC-15 | Generate On-Screen Parking Reports (+ Optional CSV) | Admin | FR-39, BR-05 |
| UC-16 | Server-Side Validation, Authorization & Integrity | System | FR-40, NFR-03, NFR-06, NFR-08, IR-01 |

---

## 4. State Transitions & Concurrency Rules

### 4.1 Parking Slot Effective State (Figure 8)
- **Inactive**: `area.is_active == False` OR `slot.is_active == False`.
- **Reserved**: `area.is_active == True` AND `slot.is_active == True` AND a `live_claims` row exists with `claim_type = 'reservation'` (after expiring due holds).
- **Occupied**: `area.is_active == True` AND `slot.is_active == True` AND a `live_claims` row exists with `claim_type = 'session'` (covers both `active` and `awaiting_payment` sessions).
- **Available**: `area.is_active == True` AND `slot.is_active == True` AND no `live_claims` row exists.

Transitions:
- `Create in active area` → `Available`
- `Available → Reserved` (atomic reservation creation + `live_claims` insert)
- `Reserved → Available` (owner cancel OR server expiry `now >= expires_at`, deletes `live_claims`)
- `Reserved → Occupied` (valid reserved vehicle entry in same area; updates `reservation.status = 'consumed'` and transfers `live_claims` from `reservation_id` to `session_id`)
- `Available → Occupied` (walk-in entry; inserts `live_claims` with `session_id`)
- `Occupied → Occupied` (first checkout sets `session.status = 'awaiting_payment'`, freezes `checkout_time`, `duration_seconds`, `billed_hours`, `fee_amount`; slot remains occupied)
- `Occupied → Available` (full payment recorded atomically: inserts `payments`, sets `session.status = 'completed'`, deletes `live_claims`)
- `Available ↔ Inactive` (admin deactivates unclaimed slot/area; reactivates slot only if parent area is active)

### 4.2 Reservation Lifecycle (Figure 7)
`confirmed` → `cancelled` | `expired` | `consumed` (terminal states cannot transition again).

### 4.3 Parking Session Lifecycle (Figures 5 & 6)
`active` → `awaiting_payment` (first checkout freezes server timestamp & fee; subsequent checkout requests are idempotent and return the frozen values) → `completed` (atomically on full payment).

### 4.4 Consistent Lock Ordering & Deadlock Prevention
All mutating transactions acquire row locks in strict deterministic order:
1. `parking_areas` (`ORDER BY area_id ASC FOR UPDATE`)
2. `parking_slots` (`ORDER BY slot_id ASC FOR UPDATE`)
3. `vehicles` (`ORDER BY vehicle_id ASC FOR UPDATE`)
4. `reservations` / `parking_sessions` / `live_claims`

Before any availability query, reservation creation, or vehicle entry check, due reservations (`status = 'confirmed' AND expires_at <= now`) are expired atomically, releasing their `live_claims` and inserting a deduplicated `reservation_expired` notification (`event_key = 'reservation_expired:<reservation_id>'`). A background expiry worker also sweeps periodically, and restart recovery runs on startup.

---

## 5. Relational Database Schema (MySQL 8 InnoDB, `utf8mb4`)

All timestamps are stored in UTC (`DATETIME(6)`). All monetary values use `DECIMAL(10,2)` in PKR.

1. **`users`**
   - `user_id` BIGINT PK AUTO_INCREMENT
   - `name` VARCHAR(120) NOT NULL
   - `email` VARCHAR(255) NOT NULL UNIQUE
   - `phone` VARCHAR(32) NULL
   - `password_hash` VARCHAR(255) NOT NULL (Argon2id)
   - `role` ENUM('driver', 'attendant', 'admin') NOT NULL
   - `is_active` BOOLEAN NOT NULL DEFAULT TRUE
   - `created_at` DATETIME(6) NOT NULL, `updated_at` DATETIME(6) NOT NULL

2. **`user_sessions`** (opaque server-side auth sessions)
   - `session_token_hash` CHAR(64) PK (SHA-256 of opaque cookie token)
   - `user_id` BIGINT NOT NULL FK → `users(user_id)`
   - `csrf_token` CHAR(64) NOT NULL
   - `created_at` DATETIME(6) NOT NULL
   - `last_activity_at` DATETIME(6) NOT NULL (enforces 30-min idle timeout; NOT updated by background poll requests)
   - `expires_at` DATETIME(6) NOT NULL (absolute session cap)
   - `revoked_at` DATETIME(6) NULL

3. **`vehicles`**
   - `vehicle_id` BIGINT PK AUTO_INCREMENT
   - `owner_id` BIGINT NULL FK → `users(user_id)` (NULL = walk-in vehicle)
   - `plate_display` VARCHAR(32) NOT NULL
   - `plate_normalized` VARCHAR(32) NOT NULL UNIQUE (uppercase alphanumeric, e.g. `ABC-123` → `ABC123`)
   - `vehicle_type` ENUM('car', 'motorcycle') NOT NULL
   - `is_active` BOOLEAN NOT NULL DEFAULT TRUE
   - `created_at` DATETIME(6) NOT NULL, `updated_at` DATETIME(6) NOT NULL

4. **`parking_areas`**
   - `area_id` BIGINT PK AUTO_INCREMENT
   - `name` VARCHAR(120) NOT NULL UNIQUE
   - `location` VARCHAR(255) NOT NULL
   - `is_active` BOOLEAN NOT NULL DEFAULT TRUE
   - `created_at` DATETIME(6) NOT NULL, `updated_at` DATETIME(6) NOT NULL

5. **`parking_rates`**
   - `rate_id` BIGINT PK AUTO_INCREMENT
   - `area_id` BIGINT NOT NULL FK → `parking_areas(area_id)`
   - `hourly_rate` DECIMAL(10,2) NOT NULL CHECK (`hourly_rate >= 0`)
   - `effective_at` DATETIME(6) NOT NULL
   - `created_by` BIGINT NULL FK → `users(user_id)`
   - INDEX `ix_parking_rates_area_effective` (`area_id`, `effective_at`, `rate_id`)

6. **`parking_slots`**
   - `slot_id` BIGINT PK AUTO_INCREMENT
   - `area_id` BIGINT NOT NULL FK → `parking_areas(area_id)`
   - `slot_number` VARCHAR(32) NOT NULL
   - `vehicle_type` ENUM('car', 'motorcycle') NOT NULL
   - `is_active` BOOLEAN NOT NULL DEFAULT TRUE
   - `created_at` DATETIME(6) NOT NULL, `updated_at` DATETIME(6) NOT NULL
   - UNIQUE `uq_parking_slots_area_number` (`area_id`, `slot_number`)

7. **`attendant_areas`**
   - `user_id` BIGINT NOT NULL FK → `users(user_id)`
   - `area_id` BIGINT NOT NULL FK → `parking_areas(area_id)`
   - `assigned_at` DATETIME(6) NOT NULL
   - PRIMARY KEY (`user_id`, `area_id`)

8. **`settings`**
   - `setting_key` VARCHAR(64) PK
   - `setting_value` VARCHAR(255) NOT NULL
   - `updated_at` DATETIME(6) NOT NULL
   - `updated_by` BIGINT NULL FK → `users(user_id)`

9. **`reservations`**
   - `reservation_id` BIGINT PK AUTO_INCREMENT
   - `reference` VARCHAR(32) NOT NULL UNIQUE (e.g. `RES-0001`)
   - `user_id` BIGINT NOT NULL FK → `users(user_id)`
   - `vehicle_id` BIGINT NOT NULL FK → `vehicles(vehicle_id)`
   - `slot_id` BIGINT NOT NULL FK → `parking_slots(slot_id)`
   - `area_id` BIGINT NOT NULL FK → `parking_areas(area_id)`
   - `confirmed_at` DATETIME(6) NOT NULL
   - `expires_at` DATETIME(6) NOT NULL
   - `status` ENUM('confirmed', 'cancelled', 'expired', 'consumed') NOT NULL
   - `closed_at` DATETIME(6) NULL
   - Snapshots (IR-06): `area_name_snapshot`, `area_location_snapshot`, `slot_number_snapshot`, `vehicle_plate_snapshot`, `vehicle_type_snapshot`
   - INDEX `ix_reservations_status_expires` (`status`, `expires_at`)

10. **`parking_sessions`**
    - `session_id` BIGINT PK AUTO_INCREMENT
    - `vehicle_id` BIGINT NOT NULL FK → `vehicles(vehicle_id)`
    - `slot_id` BIGINT NOT NULL FK → `parking_slots(slot_id)`
    - `area_id` BIGINT NOT NULL FK → `parking_areas(area_id)`
    - `rate_id` BIGINT NOT NULL FK → `parking_rates(rate_id)`
    - `reservation_id` BIGINT NULL UNIQUE FK → `reservations(reservation_id)`
    - `entry_operator_id` BIGINT NOT NULL FK → `users(user_id)`
    - `exit_operator_id` BIGINT NULL FK → `users(user_id)`
    - `entry_time` DATETIME(6) NOT NULL
    - `checkout_time` DATETIME(6) NULL
    - `hourly_rate_snapshot` DECIMAL(10,2) NOT NULL
    - Snapshots (IR-06): `area_name_snapshot`, `area_location_snapshot`, `slot_number_snapshot`, `vehicle_plate_snapshot`, `vehicle_type_snapshot`
    - `duration_seconds` INT NULL
    - `billed_hours` INT NULL
    - `fee_amount` DECIMAL(10,2) NULL
    - `status` ENUM('active', 'awaiting_payment', 'completed') NOT NULL
    - `completed_at` DATETIME(6) NULL

11. **`parking_tickets`**
    - `ticket_id` BIGINT PK AUTO_INCREMENT
    - `session_id` BIGINT NOT NULL UNIQUE FK → `parking_sessions(session_id)`
    - `reference` VARCHAR(32) NOT NULL UNIQUE (e.g. `TKT-0001`)
    - `issued_at` DATETIME(6) NOT NULL

12. **`payments`**
    - `payment_id` BIGINT PK AUTO_INCREMENT
    - `session_id` BIGINT NOT NULL UNIQUE FK → `parking_sessions(session_id)`
    - `recorded_by` BIGINT NOT NULL FK → `users(user_id)`
    - `amount` DECIMAL(10,2) NOT NULL CHECK (`amount >= 0`)
    - `method` ENUM('cash', 'simulated_digital', 'zero_fee') NOT NULL
    - `local_reference` VARCHAR(64) NULL UNIQUE
    - `paid_at` DATETIME(6) NOT NULL

13. **`live_claims`** (single source of truth for mutual exclusion across bookings & sessions)
    - `claim_id` BIGINT PK AUTO_INCREMENT
    - `vehicle_id` BIGINT NOT NULL UNIQUE FK → `vehicles(vehicle_id)`
    - `slot_id` BIGINT NOT NULL UNIQUE FK → `parking_slots(slot_id)`
    - `area_id` BIGINT NOT NULL FK → `parking_areas(area_id)`
    - `claim_type` ENUM('reservation', 'session') NOT NULL
    - `reservation_id` BIGINT NULL UNIQUE FK → `reservations(reservation_id)`
    - `session_id` BIGINT NULL UNIQUE FK → `parking_sessions(session_id)`
    - `created_at` DATETIME(6) NOT NULL
    - CHECK `ck_live_claims_exactly_one` (`(claim_type = 'reservation' AND reservation_id IS NOT NULL AND session_id IS NULL) OR (claim_type = 'session' AND session_id IS NOT NULL AND reservation_id IS NULL)`)

14. **`notifications`**
    - `notice_id` BIGINT PK AUTO_INCREMENT
    - `user_id` BIGINT NOT NULL FK → `users(user_id)`
    - `event_key` VARCHAR(120) NOT NULL UNIQUE (deduplication key, e.g. `reservation_expired:42`)
    - `event_type` ENUM('reservation_confirmed', 'reservation_cancelled', 'reservation_expired', 'parking_completed') NOT NULL
    - `message` VARCHAR(500) NOT NULL
    - `is_read` BOOLEAN NOT NULL DEFAULT FALSE
    - `created_at` DATETIME(6) NOT NULL
    - `read_at` DATETIME(6) NULL

---

## 6. REST API Outline (`/api`)

- **Health**: `GET /api/health` (DB ping + UTC server time)
- **Auth & Profile**:
  - `POST /api/auth/register` (driver-only self-registration)
  - `POST /api/auth/login` (sets HttpOnly SameSite session cookie + returns CSRF token + user profile)
  - `POST /api/auth/logout` (revokes server session, clears cookie)
  - `GET /api/auth/me` (current user; respects `X-Background-Poll: 1` so polling does not reset idle timeout)
  - `PATCH /api/profile` (driver edits own name/phone)
  - `POST /api/profile/change-password` (any authenticated role changes own password with current password check)
- **Driver Vehicles**:
  - `GET /api/vehicles`, `POST /api/vehicles`, `PATCH /api/vehicles/{vehicle_id}`, `POST /api/vehicles/{vehicle_id}/deactivate`, `POST /api/vehicles/{vehicle_id}/reactivate`
- **Public / Role-Scoped Areas & Availability**:
  - `GET /api/areas` (search by `q`, `vehicle_type`; drivers see active areas, attendants see assigned areas, admins see all; includes live counts and current rate)
  - `GET /api/areas/{area_id}/slots` (role-scoped live slot grid with server timestamp)
- **Reservations**:
  - `GET /api/reservations` (driver's own reservations)
  - `GET /api/reservations/{reservation_id}` (owner or admin only)
  - `POST /api/reservations` (create immediate hold with server expiry)
  - `POST /api/reservations/{reservation_id}/cancel` (owner cancels confirmed unexpired hold)
- **Attendant Operations & Dashboard**:
  - `GET /api/attendant/dashboard` (attendant profile summary, assigned areas with live counts/rates, KPIs, current active & awaiting-payment sessions, recent activity)
  - `GET /api/attendant/vehicles/lookup?plate=...&area_id=...` (find vehicle + check confirmed unexpired reservation for area or other area)
  - `POST /api/attendant/vehicles/walk-in` (register new walk-in vehicle; rejects existing normalized plate)
  - `POST /api/attendant/entries` (reserved or walk-in check-in → atomic session + ticket)
  - `GET /api/attendant/sessions` (live sessions in assigned areas)
  - `GET /api/attendant/activity` (attendant's own entries/checkouts/payments in assigned areas)
- **Sessions, Tickets, Checkout & Payments**:
  - `GET /api/sessions/lookup?q=...` (search by ticket ref or plate, strictly role/area/owner scoped)
  - `GET /api/sessions/{session_id}` (owner, assigned attendant, or admin)
  - `GET /api/tickets/{reference}` (owner, assigned attendant, or admin)
  - `POST /api/sessions/{session_id}/checkout` (attendant in assigned area; idempotent freeze of first checkout)
  - `POST /api/sessions/{session_id}/payments` (attendant in assigned area; atomic full settlement + slot release + completion notice)
  - `GET /api/sessions/{session_id}/receipt` (permitted receipt view)
- **Driver History & Notifications**:
  - `GET /api/driver/history` (driver's own sessions & receipts)
  - `GET /api/notifications` (driver's own notifications; supports `X-Background-Poll: 1`)
  - `POST /api/notifications/{notice_id}/read`, `POST /api/notifications/read-all`
- **Admin Management & Reporting**:
  - `POST /api/admin/areas`, `PATCH /api/admin/areas/{area_id}`, `POST /api/admin/areas/{area_id}/status`
  - `POST /api/admin/areas/{area_id}/rate`
  - `POST /api/admin/areas/{area_id}/slots`, `PATCH /api/admin/slots/{slot_id}`, `POST /api/admin/slots/{slot_id}/status`
  - `GET /api/admin/users`, `POST /api/admin/attendants`, `PUT /api/admin/attendants/{user_id}/areas`, `POST /api/admin/users/{user_id}/status`
  - `GET /api/admin/settings`, `PATCH /api/admin/settings/hold-minutes`
  - `GET /api/admin/dashboard?date=YYYY-MM-DD` (slot totals, live sessions, paid revenue for selected local date)
  - `GET /api/admin/records` (filterable bookings, sessions, payments by area, status, date, query)
  - `GET /api/admin/reports` (entries, completions, current live occupancy, paid revenue by date range & area)
  - `GET /api/admin/reports/export.csv` (Could-have optional CSV export)

---

## 7. Documented Assumptions & SRS Discrepancies

### Assumptions (Configurable Demo Defaults)
1. **Timezone:** All database timestamps are stored in UTC; UI formats dates and daily revenue/report filters in `Asia/Karachi` (`UTC+05:00`, configurable via `DISPLAY_TIMEZONE`).
2. **Currency & Billing:** Amounts are stored as `DECIMAL(10,2)` in PKR. Fee = `hourly_rate_snapshot × ceil(elapsed_seconds / 3600)`, with `elapsed_seconds == 0` billed as `0` hours (`PKR 0.00`).
3. **Default Hold Duration:** 15 minutes at seed time; admin-configurable between 5 and 60 minutes for future reservations.
4. **Plate Normalization:** Strips all whitespace and non-alphanumeric punctuation (e.g., hyphens/spaces) and uppercases (`ABC-123`, `abc 123`, `ABC123` → `ABC123`). Minimum 2 alphanumeric characters.
5. **Zero-Fee Settlement:** When a session checks out at 0 seconds (or hourly rate is PKR 0.00), `fee_amount = 0.00`; attendant settles with explicit zero settlement (`method = 'zero_fee'` or `cash` with `amount = 0.00`) so the session closes explicitly and records an auditable payment row.

### Flagged SRS Discrepancies
1. **ERD `RESERVATION` columns vs. Section 3.7 / FR-16:** Figure 9 omits `user_id` and `reference` from `RESERVATION`, while Section 3.7 and FR-16 require booking owner (`user_id`) and unique reference (`RES-xxxx`). Implemented both columns in `reservations`.
2. **Slot `Inactive` state vs. Area deactivation:** Figure 8 shows `Inactive` as a slot state entered by "Deactivate slot or area". Implemented via independent `parking_areas.is_active` and `parking_slots.is_active` flags with computed effective state so reactivating an area restores its active slots while individually deactivated slots stay inactive, and reactivating an inactive slot in an inactive area is blocked (FR-11).
3. **Attendant Area Revocation (FR-33 vs. FR-34 / TC-34):** FR-33 requires assigning at least one active area when creating an attendant; TC-34 tests removing an attendant's area assignment. Implemented: attendant creation requires ≥1 active area; admin update allows removing all assignments (resulting in zero permitted areas on all attendant endpoints).
4. **MoSCoW Count Check (Section 8.2):** Verified exact count — 30 Must FRs + 4 Must NFRs = 34 Must core requirements (+ 6 IRs); 10 Should FRs + 4 Should NFRs = 14 Should core requirements. No count discrepancy.

---

## 8. Staged Acceptance Gates

| Stage | Scope | Acceptance Gate |
|---|---|---|
| **Stage 1** | Identity, MySQL schema, Alembic migrations, Argon2id + server session/CSRF/30-min idle timeout, role dashboards shell, profile & password change | Alembic upgrades cleanly on `vpms_db` & `vpms_test_db`; `GET /api/health` ok; TC-01–05, TC-42, TC-43, TC-49 pass in pytest; login/register/profile work in UI. |
| **Stage 2** | Areas, slots, rates, attendant assignments, driver vehicles, plate normalization, availability search & live counts | TC-06–14, TC-33, TC-34, TC-40, TC-46 pass in pytest; Admin inventory & Driver search/vehicles UI verified. |
| **Stage 3** | Immediate reservations, expiry engine, `live_claims` concurrency, attendant lookup/walk-in/entry, ticket generation & lookup | TC-15–23, TC-45 (booking/entry races), TC-50 pass with real concurrent MySQL connections; Driver booking & Attendant entry UI verified. |
| **Stage 4** | Server checkout freeze, fee math (0, 1, 3599, 3600, 3601, 5400s), exact cash/simulated-digital/zero-fee payment, rollback on failure, receipts | TC-24–29, TC-45 (payment retry/failure), TC-51, TC-52 pass in pytest; Attendant checkout & receipt UI verified. |
| **Stage 5** | History, attendant activity, in-app notifications, admin driver management, hold settings, dashboard revenue, record search, reports (+ CSV), responsive UI polish | TC-30–32, TC-35–39, TC-53, TC-54 pass; 360 px & 1280 px responsive checks pass; zero fake controls or hardcoded totals. |
| **Stage 6** | Full TC-01–TC-54 verification, 50-user load test (NFR-01), frontend Vitest & Playwright E2E, restart persistence, timed backup/restore drill (NFR-08), `DEMO.md`, `README.md`, usability worksheet | All automated suites pass; `RTM.csv` and `STATUS.md` updated with honest evidence; unrun manual tests clearly marked `Not run`. |
| **Stage 7 (Master Completion)** | Dedicated Attendant Dashboard (`/attendant`) & Profile (`/attendant/profile`), `GET /api/attendant/dashboard`, `TC-49` driver-to-admin API test (`test_stage7_attendant_and_security.py`), 12 synchronized SRS diagrams, `docs/ERD.md`, plain-English `SRS v0.4` (MD + DOCX), `docs/VERIFICATION.md` | 44/44 pytest + 6/6 Vitest + Chrome E2E pass; SRS v0.3 preserved untouched; `NFR-09`–`NFR-11` segregated in Appendix A; all docs synchronized. |
