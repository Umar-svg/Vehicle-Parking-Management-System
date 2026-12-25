# Vehicle Parking Management System (VPMS) — Verification & Traceability Report

**Verification Date:** 2026-12-25  
**Jira Project:** `VPMS` (`VPMS-1`–`VPMS-56`) · **Zephyr Cycle:** `VPMS-R1` (`TC-01`–`TC-54`)  
**Synchronized SRS Baseline:** `docs/SRS_v0.4_Synchronized.md` & `docs/Vehicle_Parking_Management_System_SRS_v0.4.docx`  
**Original SRS Baseline:** `Vehicle_Parking_Management_System_SRS_Semester_Project.docx` (v0.3 — preserved untouched)

---

## 1. Reconciliation of Pytest Counts & SRS Test Case Counts

Before updating any summary metrics, this section resolves the historical count discrepancy and explains the exact relationship between pytest test items and SRS/Zephyr test cases:

### 1.1 Evolution of Pytest Test Functions (`40 → 41 → 44`)
1. **40 pytest items (Initial Stage 6 baseline):** At the end of Stage 6, `docs/STATUS.md` recorded `40 passed, 0 failed` across 7 backend test files (`test_unit_core.py`, `test_stage1_auth.py`, `test_stage2_inventory.py`, `test_stage3_reservations_entry.py`, `test_stage4_checkout.py`, `test_stage5_reporting.py`, `test_stage6_concurrency.py`).
2. **41 pytest items (Remote HTTPS cookie hardening):** During Cloudflare Quick Tunnel HTTPS verification, 1 new pytest test (`test_tc42_https_forwarded_proto_sets_secure_cookie`) was added to `backend/tests/test_stage1_auth.py` to verify that `X-Forwarded-Proto: https` automatically enables `Secure` on session cookies. Because `STATUS.md` still displayed the earlier Stage 6 number (`40`), the repository had `41` pytest items while the document stated `40`.
3. **44 pytest items (Final Master Completion — All 44 Executed & Passed):** During Phase 5 & Phase 9 completion, 3 new comprehensive tests were added in `backend/tests/test_stage7_attendant_and_security.py`:
   - `test_tc49_driver_blocked_from_admin_endpoints_and_foreign_ticket` — **explicitly closes the `TC-49` gap** by testing a Driver attempting direct HTTP requests to Admin APIs (`/api/admin/dashboard`, `/api/admin/users`, `/api/admin/areas`, `/api/admin/settings/hold-minutes`, `/api/admin/reports`), Attendant APIs (`/api/attendant/dashboard`, `/api/attendant/sessions`), and another Driver's ticket/receipt, plus unauthenticated `401` checks.
   - `test_attendant_blocked_from_admin_and_unassigned_areas` — verifies a Parking Attendant is blocked (`403`) from all Admin endpoints and from every unassigned parking area (slot grid, lookup, walk-in, entry, checkout, payment).
   - `test_attendant_dashboard_and_profile_security` — verifies `GET /api/attendant/dashboard` scopes KPIs, active sessions, awaiting-payment sessions, and activity strictly to the attendant's assigned areas and never exposes `password_hash`, `session_token_hash`, or `csrf_token`.
4. **Actual Execution Result (2026-12-25):** Running `.\scripts\run_tests.ps1 -PytestArgs @('-v')` against `vpms_test_db` executed all **44 pytest items** with **`44 passed, 0 failed`** in `65.46s`.

### 1.2 What "50 Pytest-Backed SRS Test Cases" Represents (Out of 54 Total)
Zephyr Essential cycle `VPMS-R1` tracks **54 SRS test cases (`TC-01` through `TC-54`)**:
- **50 SRS test cases are backed by the 44 pytest test items:** `TC-01`–`TC-40` (40 FRs), `TC-42`, `TC-43`, `TC-45`, `TC-46` (4 NFRs), and `TC-49`–`TC-54` (6 IRs). The number of SRS test cases (50) differs from the number of pytest test items (44) because several stateful integration test functions validate multiple linked workflow test cases in sequence (e.g., `test_tc08_tc09_tc10_tc11_area_and_slot_rules` covers 4 SRS TCs), while `test_tc26_server_fee_boundaries` uses 6 parametrized cases (`0, 1, 3599, 3600, 3601, 5400` seconds) to verify 1 SRS TC (`TC-26`).
- **4 SRS test cases are non-pytest verification procedures:**
  1. **`TC-41` (`NFR-01`):** 50-user concurrent availability load test (`scripts/load_test_nfr01.py`) — **Passed**.
  2. **`TC-48` (`NFR-08`):** Timed `mysqldump` backup & isolated restore drill (`scripts/backup_db.ps1` + `scripts/restore_drill.ps1`) — **Passed**.
  3. **`TC-47` (`NFR-07`):** Chrome & Edge responsive E2E (`360 px` & `1280 px`) (`scripts/run_e2e.ps1`) — **Blocked** overall because Google Chrome `159.0.8154.113` **Passed**, whereas Microsoft Edge headless fails inside the Windows sandbox (`crashpad TransactNamedPipe 0x6D`) and must be run locally outside the sandbox.
  4. **`TC-44` (`NFR-04`):** Timed live human usability study with 5 first-time Drivers and 5 Parking Attendants (`docs/USABILITY_WORKSHEET.md`) — **Not run** (no human results fabricated).

---

## 2. Complete Executed Test Summary (Real Evidence, 2026-12-25)

| # | Test Suite / Drill | Exact Command Executed | Target DB / Env | Real Result | Status |
|---|---|---|---|---|---|
| 1 | **Backend Pytest Suite (Stages 1–7)** | `.\scripts\run_tests.ps1 -PytestArgs @('-v')` | `vpms_test_db` | **44 passed, 0 failed** (`65.46s`), incl. 4 multi-threaded MySQL race tests & `TC-49` driver-to-admin API checks | **Passed** |
| 2 | **Frontend TypeScript Check** | `Push-Location frontend; npm run typecheck; Pop-Location` | `frontend/` | `tsc --noEmit` exited `0` (0 errors) | **Passed** |
| 3 | **Frontend Vitest Component Suite** | `Push-Location frontend; npm test; Pop-Location` | jsdom | **6 passed, 0 failed** (`App.test.tsx`: Landing, Login, Driver Dashboard, Admin Dashboard, Attendant Dashboard, Attendant Profile) | **Passed** |
| 4 | **Frontend Production Build** | `Push-Location frontend; npm run build; Pop-Location` | `frontend/dist` | Vite 6 production bundle built cleanly (`3.22s`) | **Passed** |
| 5 | **Real Google Chrome E2E (All 3 Roles + 360px/1280px)** | `$env:E2E_BROWSERS='chrome'; .\scripts\run_e2e.ps1` | `vpms_test_db` + Chrome `159.0.8154.113` | All 3 roles E2E (incl. new Attendant Dashboard `/attendant` & Profile `/attendant/profile`) + `360px` & `1280px` zero horizontal overflow, 0 console/page errors (`34s`) | **Passed** |
| 6 | **Microsoft Edge E2E (TC-47)** | `.\scripts\run_e2e.ps1` (Edge leg) | Windows sandbox | Edge headless crashes on sandbox `crashpad TransactNamedPipe 0x6D`; requires local non-sandbox Windows run | **Blocked** |
| 7 | **NFR-01 50-User Availability Load Test (`TC-41`)** | `.\backend\.venv\Scripts\python.exe scripts\load_test_nfr01.py --url http://127.0.0.1:8018 --users 50 --iterations 2` | `vpms_test_db` | `200/200` (**100.00%**) ≤ `3.0s` (target ≥ 95%); `0` errors; p50 `327.0 ms`, p95 `609.9 ms`, max `650.3 ms` | **Passed** |
| 8 | **Restart Persistence & Startup Expiry Recovery (`FR-18`)** | `.\backend\.venv\Scripts\python.exe scripts\verify_restart_persistence.py` | `vpms_test_db` | Overdue reservation automatically expired on fresh server restart; slot freed; single deduplicated notice created | **Passed** |
| 9 | **NFR-08 Backup & Isolated Restore Drill (`TC-48`)** | `.\scripts\backup_db.ps1; .\scripts\restore_drill.ps1` | `vpms_db` → `vpms_test_db` | Backup `0.27s` (`24.51 KB`); isolated restore + FK check `1.08s` (≤ `3600s` target); 15 tables (14 domain + `alembic_version`), 0 orphan rows | **Passed** |
| 10 | **Public HTTPS Remote Access Chrome E2E** | `.\scripts\run_remote_e2e.ps1` | Live `vpms_db` via Cloudflare Quick Tunnel | `12/12` checks passed in clean Chrome context (`HttpOnly=true`, `Secure=true`, `SameSite=Lax`, 0 console/5xx/mixed-content errors) | **Passed** |
| 11 | **Human Timed Usability Study (`TC-44` / `NFR-04`)** | Manual protocol in `docs/USABILITY_WORKSHEET.md` | 5 Drivers + 5 Attendants | Not conducted (requires live human participants; worksheet intentionally blank) | **Not run** |
| 12 | **Governance Sign-Offs (`VPMS-55`, `VPMS-56`)** | Team & Instructor Review | Jira `VPMS` / Zephyr `VPMS-R1` | Awaiting formal stakeholder/instructor sign-off | **Pending review** |

---

## 3. Complete Requirements-to-Implementation Comparison Matrix (Phase 8)

Status definitions used honestly across this table:
- **Implemented:** Verified directly in frontend/backend/database source code.
- **Passed:** Automated or executed drill verified on `2026-12-25` with recorded evidence.
- **Blocked:** Automated run blocked by environment limitation (Microsoft Edge crashpad inside sandbox).
- **Not run:** Requires live human participants or manual sign-off not yet performed.
- **Pending review:** Proposed addition outside approved SRS v0.3 baseline (`NFR-09`–`NFR-11`) or governance review (`VPMS-55`, `VPMS-56`).

### 3.1 Functional Requirements (`FR-01` to `FR-40`)

| Req ID | Jira | Plain-English Summary | Frontend Page / Module | Backend API / Service | DB Table(s) | Test Case | Impl. Status | Verif. Status | Evidence / Explanation |
|---|---|---|---|---|---|---|---|---|---|
| `FR-01` | `VPMS-1` | Driver self-registration (unique email, 8+ char password, no role escalation) | `LoginPage.tsx` (`/login`) | `POST /api/auth/register`; `auth_service.register_driver` | `users` | `TC-01` | Implemented | **Passed** | `test_stage1_auth.py::test_tc01_driver_registration` (44/44 pytest) |
| `FR-02` | `VPMS-2` | Login credential & active-status check + role routing | `LoginPage.tsx`; `App.tsx` | `POST /api/auth/login`; `auth_service.authenticate_user` | `users`, `user_sessions` | `TC-02` | Implemented | **Passed** | `test_stage1_auth.py::test_tc02_login_roles_and_invalid` + Chrome E2E |
| `FR-03` | `VPMS-3` | Secure logout revoking server session and cookie | `Layout.tsx` | `POST /api/auth/logout`; `auth_service.revoke_session` | `user_sessions` | `TC-03` | Implemented | **Passed** | `test_stage1_auth.py::test_tc03_logout_ends_session` |
| `FR-04` | `VPMS-4` | Server-side role, ownership, and assigned-area authorization | `App.tsx` (`RequireAuth`); all pages | `deps.get_auth_context`; `require_roles`; `assert_attendant_assigned_area` | `users`, `user_sessions`, `attendant_areas` | `TC-04` | Implemented | **Passed** | `test_stage1_auth.py` + `test_stage7_attendant_and_security.py` |
| `FR-05` | `VPMS-5` | Driver profile edit, Attendant dedicated profile view, all-role password change | `ProfilePage.tsx` (`/profile`); `AttendantProfilePage.tsx` (`/attendant/profile`) | `PATCH /api/profile`; `POST /api/profile/change-password` | `users`, `user_sessions`, `attendant_areas` | `TC-05` | Implemented | **Passed** | `test_stage1_auth.py::test_tc05_profile_and_password_change` + `test_stage7_attendant_and_security.py` + Vitest + Chrome E2E |
| `FR-06` | `VPMS-6` | Vehicle registration (Driver & walk-in) with plate normalization & no hijacking | `DriverVehiclesPage.tsx`; `AttendantConsolePage.tsx` | `POST /api/vehicles`; `POST /api/attendant/vehicles/walk-in` | `vehicles` | `TC-06` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc06_vehicle_plate_normalization_and_no_hijack` |
| `FR-07` | `VPMS-7` | Driver edit/deactivate own vehicle only when no live claim exists | `DriverVehiclesPage.tsx` | `PATCH /api/vehicles/{id}`; `POST /api/vehicles/{id}/deactivate` | `vehicles`, `live_claims` | `TC-07` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc07_vehicle_edit_and_live_block` |
| `FR-08` | `VPMS-8` | Admin create parking area with unique name, location & rate ≥ 0 | `AdminAreasPage.tsx` | `POST /api/admin/areas`; `inventory_service.create_area` | `parking_areas`, `parking_rates` | `TC-08` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc08_tc09_tc10_tc11_area_and_slot_rules` |
| `FR-09` | `VPMS-9` | Admin edit/toggle area; block deactivate if live claim; hide inactive from drivers | `AdminAreasPage.tsx` | `PATCH /api/admin/areas/{id}`; `POST /api/admin/areas/{id}/status` | `parking_areas`, `live_claims` | `TC-09` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc08_tc09_tc10_tc11_area_and_slot_rules` |
| `FR-10` | `VPMS-10` | Admin add typed Car/Motorcycle slot with unique `(area_id, slot_number)` | `AdminAreasPage.tsx` | `POST /api/admin/areas/{id}/slots` | `parking_slots` | `TC-10` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc08_tc09_tc10_tc11_area_and_slot_rules` |
| `FR-11` | `VPMS-11` | Admin edit/deactivate unclaimed slot; block reactivate in inactive area | `AdminAreasPage.tsx` | `PATCH /api/admin/slots/{id}`; `POST /api/admin/slots/{id}/status` | `parking_slots`, `parking_areas`, `live_claims` | `TC-11` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc08_tc09_tc10_tc11_area_and_slot_rules` |
| `FR-12` | `VPMS-12` | Admin update nonnegative hourly rate for future entries only | `AdminAreasPage.tsx` | `POST /api/admin/areas/{id}/rate` | `parking_rates`, `parking_sessions` | `TC-12` | Implemented | **Passed** | `test_stage4_checkout.py::test_tc12_tc24_tc25_rate_snapshot_and_idempotent_checkout_freeze` |
| `FR-13` | `VPMS-13` | Live DB-derived slot statuses & counts scoped by role | `DriverFindParkingPage.tsx`; `AttendantSlotsPage.tsx`; `AdminAreasPage.tsx` | `GET /api/areas`; `GET /api/areas/{id}/slots` | `parking_areas`, `parking_slots`, `live_claims`, `reservations` | `TC-13` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc13_tc14_counts_and_search` |
| `FR-14` | `VPMS-14` | Driver search active areas by keyword & vehicle type | `DriverFindParkingPage.tsx` (`/driver`) | `GET /api/areas?q=&vehicle_type=` | `parking_areas`, `parking_slots`, `parking_rates`, `live_claims` | `TC-14` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc13_tc14_counts_and_search` |
| `FR-15` | `VPMS-15` | Atomic compatible slot reservation preventing double booking | `DriverFindParkingPage.tsx` | `POST /api/reservations`; `reservation_service.create_reservation` | `reservations`, `live_claims`, `parking_slots`, `vehicles`, `settings` | `TC-15` | Implemented | **Passed** | `test_stage3_reservations_entry.py` + `test_stage6_concurrency.py` |
| `FR-16` | `VPMS-16` | Unique reservation reference (`RES-xxxxx`), expiry & live countdown | `DriverBookingsPage.tsx` (`/driver/bookings`) | `GET /api/reservations`; `GET /api/reservations/{id}` | `reservations` | `TC-16` | Implemented | **Passed** | `test_stage3_reservations_entry.py::test_tc15_tc16_tc17_reservation_lifecycle_and_authz` |
| `FR-17` | `VPMS-17` | Owner cancels own confirmed unexpired hold; frees slot & notifies | `DriverBookingsPage.tsx` | `POST /api/reservations/{id}/cancel` | `reservations`, `live_claims`, `notifications` | `TC-17` | Implemented | **Passed** | `test_stage3_reservations_entry.py::test_tc15_tc16_tc17_reservation_lifecycle_and_authz` |
| `FR-18` | `VPMS-18` | Automatic expiry at `now >= expires_at` (sync, sweep & restart) + dedup notice | Availability / Entry / Startup | `expiry_service.expire_due_reservations` | `reservations`, `live_claims`, `notifications` | `TC-18` | Implemented | **Passed** | `test_stage3_reservations_entry.py` + `scripts/verify_restart_persistence.py` |
| `FR-19` | `VPMS-19` | Attendant plate lookup & non-hijacking walk-in registration in assigned area | `AttendantConsolePage.tsx` (`/attendant/operations`) | `GET /api/attendant/vehicles/lookup`; `POST /api/attendant/vehicles/walk-in` | `vehicles`, `reservations`, `live_claims` | `TC-19` | Implemented | **Passed** | `test_stage3_reservations_entry.py::test_tc19_tc20_tc21_tc22_tc23_tc50_entry_tickets_and_authz` |
| `FR-20` | `VPMS-20` | Reservation verification on entry (valid matched; expired ignored; other-area blocks) | `AttendantConsolePage.tsx` | `entry_service.lookup_vehicle_for_entry`; `create_entry` | `reservations`, `live_claims` | `TC-20` | Implemented | **Passed** | `test_stage3_reservations_entry.py` |
| `FR-21` | `VPMS-21` | Atomic reserved/walk-in entry, rate/label snapshots & `Occupied` slot state | `AttendantConsolePage.tsx` | `POST /api/attendant/entries`; `entry_service.create_entry` | `parking_sessions`, `parking_tickets`, `reservations`, `live_claims`, `parking_rates` | `TC-21` | Implemented | **Passed** | `test_stage3_reservations_entry.py` + `test_stage6_concurrency.py` |
| `FR-22` | `VPMS-22` | Unique digital parking ticket (`TKT-xxxxx`) per valid entry; zero orphan tickets | `AttendantConsolePage.tsx`; `TicketModal` | `entry_service.create_entry` | `parking_tickets`, `parking_sessions` | `TC-22` | Implemented | **Passed** | `test_stage3_reservations_entry.py` |
| `FR-23` | `VPMS-23` | Role/owner/area-scoped session & ticket retrieval | `AttendantConsolePage.tsx`; `DriverBookingsPage.tsx` | `GET /api/sessions/lookup`; `GET /api/tickets/{ref}`; `GET /api/sessions/{id}` | `parking_sessions`, `parking_tickets`, `vehicles` | `TC-23` | Implemented | **Passed** | `test_stage3_reservations_entry.py` + `test_stage7_attendant_and_security.py` |
| `FR-24` | `VPMS-24` | First checkout freezes exit (`Awaiting Payment`, slot stays `Occupied`); idempotent | `AttendantConsolePage.tsx` | `POST /api/sessions/{id}/checkout`; `checkout_service.freeze_checkout` | `parking_sessions`, `live_claims` | `TC-24` | Implemented | **Passed** | `test_stage4_checkout.py::test_tc12_tc24_tc25_rate_snapshot_and_idempotent_checkout_freeze` |
| `FR-25` | `VPMS-25` | Server-clock duration calculation (`checkout_time - entry_time`) | `AttendantConsolePage.tsx` | `checkout_service.freeze_checkout` | `parking_sessions` | `TC-25` | Implemented | **Passed** | `test_stage4_checkout.py` (90-min = 5400s verified) |
| `FR-26` | `VPMS-26` | Exact started-hour PKR fee using saved entry hourly rate | `AttendantConsolePage.tsx` | `security.calculate_parking_fee` | `parking_sessions` | `TC-26` | Implemented | **Passed** | `test_stage4_checkout.py::test_tc26_server_fee_boundaries` (6 boundaries) |
| `FR-27` | `VPMS-27` | Exact full Cash, Simulated Digital (unique local ref), or Zero-Fee payment | `AttendantConsolePage.tsx` | `POST /api/sessions/{id}/payments`; `checkout_service.record_payment` | `payments`, `parking_sessions` | `TC-27` | Implemented | **Passed** | `test_stage4_checkout.py::test_tc27_tc28_tc29_tc51_tc52_payment_validation_rollback_and_receipt` |
| `FR-28` | `VPMS-28` | Atomic settlement, slot release, rollback on failure, no duplicate payment | `AttendantConsolePage.tsx` | `checkout_service.record_payment` | `payments`, `parking_sessions`, `live_claims`, `notifications` | `TC-28` | Implemented | **Passed** | `test_stage4_checkout.py` + `test_stage6_concurrency.py` |
| `FR-29` | `VPMS-29` | Printable receipt with clear payment mode label; unauthorized users denied | `ReceiptModal` (Driver/Attendant/Admin) | `GET /api/sessions/{id}/receipt` | `parking_sessions`, `parking_tickets`, `payments` | `TC-29` | Implemented | **Passed** | `test_stage4_checkout.py` + `test_stage7_attendant_and_security.py` |
| `FR-30` | `VPMS-30` | Driver history + dedicated Attendant Dashboard & Activity in assigned areas | `DriverHistoryPage.tsx`; `AttendantDashboardPage.tsx` (`/attendant`); `AttendantActivityPage.tsx` | `GET /api/driver/history`; `GET /api/attendant/dashboard`; `GET /api/attendant/activity` | `parking_sessions`, `parking_tickets`, `payments`, `attendant_areas` | `TC-30` | Implemented | **Passed** | `test_stage5_reporting.py` + `test_stage7_attendant_and_security.py` + Vitest + Chrome E2E |
| `FR-31` | `VPMS-31` | Deduplicated in-app notifications for 4 lifecycle events | `DriverNotificationsPage.tsx` | `expiry_service.create_notification_dedup` | `notifications` | `TC-31` | Implemented | **Passed** | `test_stage5_reporting.py::test_tc30_tc31_tc32_tc53_history_activity_and_notifications` |
| `FR-32` | `VPMS-32` | Driver views own notices and marks own notices read (foreign denied 403) | `DriverNotificationsPage.tsx`; `Layout.tsx` | `GET /api/notifications`; `POST /api/notifications/{id}/read`; `/read-all` | `notifications` | `TC-32` | Implemented | **Passed** | `test_stage5_reporting.py` |
| `FR-33` | `VPMS-33` | Admin creates Attendant with ≥ 1 assigned active area | `AdminAccountsPage.tsx` | `POST /api/admin/attendants` | `users`, `attendant_areas` | `TC-33` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc33_tc34_attendant_provisioning_and_revocation` |
| `FR-34` | `VPMS-34` | Admin updates Attendant areas / deactivates Attendant revoking access immediately | `AdminAccountsPage.tsx` | `PUT /api/admin/attendants/{id}/areas`; `POST /api/admin/users/{id}/status` | `users`, `attendant_areas`, `user_sessions` | `TC-34` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc33_tc34_attendant_provisioning_and_revocation` |
| `FR-35` | `VPMS-35` | Admin manages eligible Driver accounts (blocks active claim; preserves history) | `AdminAccountsPage.tsx` | `GET /api/admin/users`; `POST /api/admin/users/{id}/status` | `users`, `vehicles`, `live_claims`, `user_sessions` | `TC-35` | Implemented | **Passed** | `test_stage5_reporting.py` |
| `FR-36` | `VPMS-36` | Admin configures hold duration (`5–60` min) for future reservations | `AdminAccountsPage.tsx` | `GET /api/admin/settings`; `PATCH /api/admin/settings/hold-minutes` | `settings`, `reservations` | `TC-36` | Implemented | **Passed** | `test_stage5_reporting.py` |
| `FR-37` | `VPMS-37` | Admin Dashboard live totals + `Asia/Karachi` calendar-day paid revenue | `AdminDashboardPage.tsx` (`/admin`) | `GET /api/admin/dashboard` | `parking_slots`, `parking_sessions`, `payments`, `live_claims` | `TC-37` | Implemented | **Passed** | `test_stage5_reporting.py` |
| `FR-38` | `VPMS-38` | Admin filterable records (reservations, sessions, payments) | `AdminRecordsPage.tsx` (`/admin/records`) | `GET /api/admin/records` | `reservations`, `parking_sessions`, `payments`, `parking_tickets` | `TC-38` | Implemented | **Passed** | `test_stage5_reporting.py` |
| `FR-39` | `VPMS-39` | Admin reports separating period totals from live occupancy + CSV export | `AdminReportsPage.tsx` (`/admin/reports`) | `GET /api/admin/reports`; `GET /api/admin/reports/export.csv` | `parking_sessions`, `payments`, `parking_slots`, `live_claims` | `TC-39` | Implemented | **Passed** | `test_stage5_reporting.py` |
| `FR-40` | `VPMS-40` | Server-side strict validation & atomic rollback on failure | All forms & API routes | Pydantic `StrictModel` + SQLAlchemy transactions | All 14 tables | `TC-40` | Implemented | **Passed** | `test_stage2_inventory.py` + `test_stage4_checkout.py` |

### 3.2 Non-Functional Requirements (`NFR-01` to `NFR-08`)

| Req ID | Jira | Plain-English Summary | Module / Script | Test Case | Impl. Status | Verif. Status | Evidence / Explanation |
|---|---|---|---|---|---|---|---|
| `NFR-01` | `VPMS-41` | ≥ 95% of 50-user availability requests complete ≤ 3.0s | `GET /api/areas`, `GET /api/areas/{id}/slots` | `TC-41` | Implemented | **Passed** | `load_test_nfr01.py`: 200/200 (100.00%) ≤ 3s; p95 `609.9 ms`, max `650.3 ms`, 0 errors |
| `NFR-02` | `VPMS-42` | Argon2id hashes, HttpOnly/SameSite/Secure cookies, CSRF, 30-min idle timeout | `security.py`, `deps.py`, `auth.py` | `TC-42` | Implemented | **Passed** | `test_stage1_auth.py` (incl. `X-Background-Poll` & `X-Forwarded-Proto: https`) + public HTTPS Chrome check |
| `NFR-03` | `VPMS-43` | Server-side 401/403 RBAC, ownership & assigned-area checks on every protected API | `deps.py` + all domain services | `TC-43` | Implemented | **Passed** | `test_stage1_auth.py`..`test_stage7_attendant_and_security.py` |
| `NFR-04` | `VPMS-44` | ≥ 4/5 first-time drivers register ≤ 3 min; ≥ 4/5 attendants checkout ≤ 2 min | `docs/USABILITY_WORKSHEET.md` | `TC-44` | Implemented (Protocol Ready) | **Not run** | Requires live human participants; zero fabricated results |
| `NFR-05` | `VPMS-45` | Concurrency safety, deterministic lock order, rollback on pre-commit crash | `live_claims` + row locks + services | `TC-45` | Implemented | **Passed** | `test_stage6_concurrency.py` (4/4 parallel MySQL race tests) |
| `NFR-06` | `VPMS-46` | InnoDB PK, FK (`RESTRICT`), UQ, and CHECK constraints | `0001_initial_schema.py`, `entities.py` | `TC-46` | Implemented | **Passed** | `test_stage2_inventory.py::test_tc46_db_integrity_constraints` |
| `NFR-07` | `VPMS-47` | Chrome & Edge responsive usability at `360 px` and `1280 px` | `frontend/src/styles/app.css`, `run_e2e.mjs` | `TC-47` | Implemented | **Blocked** | **Chrome `159.0.8154.113` Passed** (`360px` & `1280px` zero overflow); **Edge Blocked** in Windows sandbox (`crashpad 0x6D`) — run `.\scripts\run_e2e.ps1` locally outside sandbox |
| `NFR-08` | `VPMS-48` | Backup & isolated restore drill within 60 minutes + daily schedule docs | `backup_db.ps1`, `restore_drill.ps1`, `README.md` | `TC-48` | Implemented | **Passed** | Backup `0.27s`; isolated restore + FK check `1.08s` (0 orphan rows) |

### 3.3 Inverse Requirements (`IR-01` to `IR-06`)

| Req ID | Jira | Plain-English Summary | Module / Enforcement | Test Case | Impl. Status | Verif. Status | Evidence / Explanation |
|---|---|---|---|---|---|---|---|
| `IR-01` | `VPMS-49` | No unauthorized admin, cross-driver, or unassigned-area access | `deps.py` + service checks + UI route guards | `TC-49` | Implemented | **Passed** | **Gap closed:** `test_stage7_attendant_and_security.py::test_tc49_driver_blocked_from_admin_endpoints_and_foreign_ticket` + `test_attendant_blocked_from_admin_and_unassigned_areas` |
| `IR-02` | `VPMS-50` | No inactive, incompatible, occupied, or double-booked slot allocation | `reservation_service`, `entry_service`, `live_claims` | `TC-50` | Implemented | **Passed** | `test_stage3_reservations_entry.py` + `test_stage6_concurrency.py` |
| `IR-03` | `VPMS-51` | No real payment gateway, card number, CVV, or OTP acceptance | `PaymentCreateRequest(StrictModel)` (`extra="forbid"`) | `TC-51` | Implemented | **Passed** | `test_stage4_checkout.py` (extra `card_number`/`otp` rejected `422`) |
| `IR-04` | `VPMS-52` | No premature slot release, checkout mutation, partial payment, or double payment | `checkout_service`, `payments.UQ(session_id)` | `TC-52` | Implemented | **Passed** | `test_stage4_checkout.py` + `test_stage6_concurrency.py` |
| `IR-05` | `VPMS-53` | Core workflows never require physical sensors, gates, ANPR, GPS, or SMS/email | Self-contained React + FastAPI + MySQL 8 | `TC-53` | Implemented | **Passed** | `test_stage5_reporting.py` + Chrome E2E |
| `IR-06` | `VPMS-54` | Completed history, tickets, snapshots, and receipts remain immutable | Snapshot columns + soft deactivation (`is_active`) | `TC-54` | Implemented | **Passed** | `test_stage5_reporting.py::test_tc35_tc36_tc37_tc38_tc39_tc54_...` |

### 3.4 Supporting Rules (`BR`, `DR`, `SR`), Governance & Proposed Additions

| ID Group | Impl. Status | Verif. Status | Notes |
|---|---|---|---|
| `BR-01`–`BR-05` | Implemented | **Passed** (except `BR-03` human timing via `TC-44` = Not run) | Verified through linked `FR`/`IR` test suites |
| `DR-01`–`DR-06` | Implemented | **Passed** | Verified sequentially and under real MySQL concurrency |
| `SR-01`–`SR-04` | Implemented | **Passed** (`SR-01` Edge check = Blocked in sandbox) | React + FastAPI + MySQL 8 InnoDB + local settlement + in-app notices |
| `VPMS-55` (RTM Validation) | Docs Ready | **Pending review** | `docs/RTM.csv` synchronized; awaits team/instructor sign-off |
| `VPMS-56` (Change Request Review) | Docs Ready | **Pending review** | No unapproved scope applied; awaits CCB/instructor review |
| `NFR-09`, `NFR-10`, `NFR-11` | Appendix A Only | **Pending review** | Segregated in SRS v0.4 Appendix A (*Proposed Additions — Pending Approval*) |

---

## 4. Mismatches Found Between SRS v0.3 & Actual Software — And How They Were Resolved

| # | Area | Mismatch Identified During Inspection | Resolution Applied |
|---|---|---|---|
| 1 | **Parking Attendant Experience** | Attendant landed directly on `/attendant/operations` with no dedicated Dashboard summary and `/profile` had no dedicated Attendant Profile showing assigned areas. | Implemented `GET /api/attendant/dashboard`, `AttendantDashboardPage.tsx` (`/attendant`), and `AttendantProfilePage.tsx` (`/attendant/profile`), with full backend/Vitest/Chrome E2E tests and updated SRS v0.4 + Figure 7. |
| 2 | **`TC-49` (`IR-01`) Test Gap** | Earlier `test_tc04_and_tc49_role_restrictions` checked Attendant-to-Admin and Driver-to-Driver isolation, but lacked an explicit Driver-to-Admin API call assertion. | Added `test_tc49_driver_blocked_from_admin_endpoints_and_foreign_ticket` in `test_stage7_attendant_and_security.py` and executed all 44/44 pytest tests. |
| 3 | **SRS v0.3 ERD (Figure 9) vs. Schema** | Original Figure 9 omitted `user_sessions`, `attendant_areas`, `settings`, `live_claims`, `reservations.user_id`, `reservations.reference`, and snapshot columns. | Documented the exact 14-table schema in `docs/ERD.md` and generated synchronized Figure 4 (`fig04_erd.png`) in SRS v0.4 matching `0001_initial_schema.py` and `entities.py`. |
| 4 | **Pytest Count Discrepancy (`40` vs. `41`)** | `STATUS.md` still said `40 passed` after 1 HTTPS cookie test was added (`41`). | Reconciled explicitly in Section 1 above, added 3 new security/attendant tests, executed **44/44 passed**, and synchronized all docs. |
| 5 | **Proposed `NFR-09`, `NFR-10`, `NFR-11`** | Unapproved NFRs must not be mixed into approved SRS v0.3 requirements. | Placed strictly in **SRS v0.4 Appendix A: Proposed Additions — Pending Approval** with status `Pending review`. |

## Reproduce the Peshawar demo

As administrator, create Hayatabad Parking (Demo) in Phase 7, Hayatabad, Peshawar at PKR 80/hour and University Road Parking (Demo) in University Town, Peshawar at PKR 100/hour. Give each area two car slots and one motorcycle slot. These are sample rates. For entry tests assign a test attendant to the selected area.

In the local admin check, the dashboard increased from 11 to 17 total slots. Each report showed three available slots and zero revenue. Repeating U-01 in University Road was rejected. In a separate driver check, the app rejected a duplicate of PSH-2601 and released Central Parking A-01 after cancellation.

