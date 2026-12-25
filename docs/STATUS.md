# Vehicle Parking Management System (VPMS) — Project Status

**Last Updated:** 2026-12-25 (local)  
**Jira Project:** `VPMS` (`VPMS-1`–`VPMS-56`) · **Zephyr Cycle:** `VPMS-R1`  
**Original SRS v0.3:** `Vehicle_Parking_Management_System_SRS_Semester_Project.docx` *(Preserved Untouched)*  
**Synchronized SRS v0.4:** `docs/SRS_v0.4_Synchronized.md` & `docs/Vehicle_Parking_Management_System_SRS_v0.4.docx`  
**Overall Readiness Verdict:** **Submission-Ready & Verified (44/44 Backend Pytest, 6/6 Frontend Vitest, Real Chrome E2E Across All 3 Roles + 360px/1280px, 52/54 SRS Test Cases Passed Automated, 12 Synchronized Figures)**

---

## 0. Remote Access Verification (Cloudflare Quick Tunnel)

- **Remote access:** Temporary HTTPS tunnel (HTTP/2 tunnel to `http://localhost:5173`, proxying `/api` to `http://127.0.0.1:8000`; MySQL `127.0.0.1:3306` remains strictly local).
- **Reusable Scripts:** `scripts/start-remote-access.ps1`, `scripts/stop-remote-access.ps1`, `scripts/keep-remote-access-alive.ps1`, `scripts/run_remote_e2e.ps1`.
- **Verified in Real Google Chrome (`159.0.8154.113`):** 12/12 public HTTPS E2E checks passed across clean incognito contexts (`HttpOnly=true`, `Secure=true`, `SameSite=Lax`, 0 console/page/5xx/mixed-content errors, 360 px & 1280 px zero overflow) plus MySQL `vpms_db` persistence verification.

---

## 1. Completed Stages (Stages 1–7)

| Stage | Scope Implemented | Verification & Executed Evidence |
|---|---|---|
| **Audit & Setup** | Environment verified (Python 3.15.2, Node 24.24.0, npm 11.21.3, MySQL 8.0.45, Git 2.56.0); dedicated `vpms_app` MySQL user & `.env`; Git backup branch `completion/srs-v0.4-and-attendant` | Binary wheels installed in `backend/.venv` and `frontend/node_modules`; Alembic `0001_initial_schema` migrated cleanly on `vpms_db` & `vpms_test_db`. |
| **Stage 1: Identity & Data Foundation** | 14 MySQL 8 InnoDB tables, Argon2id hashing, opaque server sessions (`HttpOnly`, `SameSite=lax`, auto-`Secure` over HTTPS), CSRF verification, 30-min idle timeout immune to `X-Background-Poll`, role guards, profile & password change | `test_unit_core.py` (10 passed) + `test_stage1_auth.py` (8 passed incl. HTTPS `X-Forwarded-Proto` test): TC-01..TC-05, TC-42, TC-43. |
| **Stage 2: Inventory & Availability** | Admin areas, locations, nonnegative rates, typed Car/Motorcycle slots, deactivation/reactivation guards, attendant provisioning & area assignments, driver vehicles & plate normalization (`ABC-123` = `ABC123`), live role-scoped availability search | `test_stage2_inventory.py` (6 passed): TC-06..TC-11, TC-13, TC-14, TC-33, TC-34, TC-40, TC-46. |
| **Stage 3: Reservations & Entry** | Immediate holds (default 15 min, configurable 5–60), live server countdown, owner cancel, expiry engine (sync + startup recovery + 30s sweep), `live_claims` mutual exclusion, attendant plate lookup, non-hijacking walk-in, reserved/walk-in entry, unique tickets & scoped lookup | `test_stage3_reservations_entry.py` (3 passed) + `verify_restart_persistence.py` (PASSED): TC-15..TC-23, TC-50. |
| **Stage 4: Checkout & Settlement** | Server-frozen idempotent checkout (`Awaiting Payment` keeping slot `Occupied`), exact started-hour PKR fee math (0, 1, 3599, 3600, 3601, 5400s), exact Cash / Simulated Digital (unique local ref, zero card/OTP fields) / Zero-Fee atomic payment, pre-commit crash rollback, printable receipts | `test_stage4_checkout.py` (8 passed): TC-12, TC-24..TC-29, TC-51, TC-52. |
| **Stage 5: Complete UI & Reporting** | Driver history & deduplicated in-app notifications, attendant activity, admin driver management, hold duration setting, `Asia/Karachi` dashboard revenue, filterable records, reports separating period totals from live occupancy + CSV export, responsive React/TS UI | `test_stage5_reporting.py` (2 passed): TC-30..TC-32, TC-35..TC-39, TC-53, TC-54. |
| **Stage 6: Verification & Delivery** | Multi-threaded MySQL concurrency suite (`4/4` races), 50-user NFR-01 load test, restart persistence check, timed NFR-08 backup & isolated restore drill, Chrome E2E, `docs/DEMO.md`, `docs/USABILITY_WORKSHEET.md`, `README.md` | See Executed Test Summary below & `docs/VERIFICATION.md`. |
| **Stage 7: Master Completion (Attendant Module + SRS v0.4)** | Dedicated **Attendant Dashboard** (`/attendant`), **Attendant Profile** (`/attendant/profile`), `GET /api/attendant/dashboard`, closed `TC-49` driver-to-admin API gap (`test_stage7_attendant_and_security.py`), 12 synchronized 2x PNG diagrams, `docs/ERD.md`, plain-English `SRS v0.4` (MD + DOCX with Appendix A for `NFR-09`–`NFR-11`), `docs/VERIFICATION.md` | **44/44 pytest** (`65.46s`), **6/6 Vitest**, `tsc --noEmit` (0 errors), Vite build (`3.22s`), real Chrome E2E (`34s`) covering Attendant Dashboard & Profile at `360px` & `1280px`. |

---

## 2. Executed Test Summary (Honest Counts, 2026-12-25)

*See `docs/VERIFICATION.md` Section 1 for the complete reconciliation of `40 → 41 → 44` pytest test items and the `50` pytest-backed SRS test cases out of `54` total.*

| Verification Suite | Command | Real Executed Result |
|---|---|---|
| **Backend Pytest (Stages 1–7 incl. MySQL concurrency & `TC-49`)** | `.\scripts\run_tests.ps1 -PytestArgs @('-v')` | **44 passed, 0 failed** (`65.46s`) on `vpms_test_db` |
| **Frontend TypeScript + Vitest + Vite Build** | `npm run typecheck; npm test; npm run build` | **6 passed, 0 failed**; 0 TS errors; clean production bundle (`3.22s`) |
| **Real Chrome E2E & Responsive Check (`TC-47` / `NFR-07`)** | `$env:E2E_BROWSERS='chrome'; .\scripts\run_e2e.ps1` | **Google Chrome `159.0.8154.113`: PASSED** (all 3 roles incl. Attendant Dashboard & Profile + `360px` & `1280px` zero overflow, `34s`). **Microsoft Edge: Blocked** in sandbox (`crashpad 0x6D`) — run `.\scripts\run_e2e.ps1` locally outside sandbox. |
| **Restart Persistence & Startup Expiry Recovery (`FR-18`)** | `.\backend\.venv\Scripts\python.exe scripts\verify_restart_persistence.py` | **PASSED** (overdue hold expired automatically on restart; slot freed; deduplicated notice emitted) |
| **NFR-01 / `TC-41` 50-User Availability Load Test** | `.\backend\.venv\Scripts\python.exe scripts\load_test_nfr01.py --url http://127.0.0.1:8018 --users 50 --iterations 2` | **PASSED** — `200/200` (**100.00%**) ≤ `3s` (target ≥ 95%); 0 errors; p50 `327.0 ms`, p95 `609.9 ms`, max `650.3 ms` |
| **NFR-08 / `TC-48` Backup & Isolated Restore Drill** | `.\scripts\backup_db.ps1; .\scripts\restore_drill.ps1` | **PASSED** — Backup `0.27s` (`24.51 KB`), isolated restore + FK integrity check in `vpms_test_db`: **`1.08s`** (target ≤ 60 min); 15 tables, 0 orphan rows |
| **Human Timed Usability Study (`TC-44` / `NFR-04`)** | Manual protocol in `docs/USABILITY_WORKSHEET.md` | **Not run** (awaits 5 real first-time drivers & 5 attendants; zero fabricated results) |

### RTM Status Breakdown (`docs/RTM.csv`, Zephyr Cycle `VPMS-R1`)
- **TC-01–TC-54 (54 total SRS test cases):** **52 Passed** (`50` pytest-backed + `TC-41` + `TC-48`), **1 Blocked** (`TC-47` Chrome Passed / Edge Blocked in sandbox), **1 Not run** (`TC-44` human usability study).
- **Governance items:** `VPMS-55` (RTM Validation) and `VPMS-56` (Change Request Review) remain `Not run` pending formal team/instructor sign-off.
- **Proposed Additions (`NFR-09`, `NFR-10`, `NFR-11`):** Segregated in SRS v0.4 **Appendix A: Proposed Additions — Pending Approval** (`Pending review`).

---

## 3. Remaining Manual Checks (For Team / Instructor)

1. Run `.\scripts\run_e2e.ps1` locally outside the sandbox in Windows PowerShell to complete the automated **Microsoft Edge** check (`TC-47` / `VPMS-47`).
2. Conduct the live 5-driver & 5-attendant timed usability study using `docs/USABILITY_WORKSHEET.md` (`TC-44` / `VPMS-44`).
3. Complete formal stakeholder/instructor validation (`VPMS-55`) and change-request review (`VPMS-56`, including Appendix A items `NFR-09`–`NFR-11`), then record outcomes in Jira (`VPMS`) and Zephyr (`VPMS-R1`).
