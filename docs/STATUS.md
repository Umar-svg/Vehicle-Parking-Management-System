# Vehicle Parking Management System (VPMS) — Project Status

**Last Updated:** 2026-12-25 (local)  
**Jira Project:** `VPMS` (`VPMS-1`–`VPMS-56`) · **Zephyr Cycle:** `VPMS-R1`  
**Overall Readiness Verdict:** **Demo-Ready & Remote-Access Verified via Cloudflare Quick Tunnel (52/54 SRS Test Cases Passed Automated; 12/12 Public HTTPS Chrome E2E Checks Passed)**

---

## 0. Remote Access Verification (Cloudflare Quick Tunnel)

- **Remote access:** Temporary HTTPS tunnel (HTTP/2 tunnel to `http://localhost:5173`, proxying `/api` to `http://127.0.0.1:8000`; MySQL `127.0.0.1:3306` remains strictly local).
- **Reusable Scripts:** `scripts/start-remote-access.ps1`, `scripts/stop-remote-access.ps1`, `scripts/run_remote_e2e.ps1`.
- **Verified in Real Google Chrome (`159.0.8154.113`):** 12/12 public HTTPS E2E checks passed across clean incognito contexts (`HttpOnly=true`, `Secure=true`, `SameSite=Lax`, 0 console/page/5xx/mixed-content errors, 360 px & 1280 px zero overflow) plus MySQL `vpms_db` persistence verification.

---

## 1. Completed Stages (Stages 1–6)

| Stage | Scope Implemented | Verification & Executed Evidence |
|---|---|---|
| **Audit & Setup** | Environment verified (Python 3.15.2, Node 24.24.0, npm 11.21.3, MySQL 8.0.45, Git 2.56.0); dedicated `vpms_app` MySQL user & `.env`; `docs/PLAN.md`, `docs/RTM.csv`, `docs/STATUS.md` | All dependencies installed with binary wheels in `backend/.venv` and `frontend/node_modules`; migrations applied cleanly to `vpms_db` and `vpms_test_db`. |
| **Stage 1: Identity & Data Foundation** | 14 MySQL 8 InnoDB tables (`0001_initial_schema`), Argon2id hashing, opaque server sessions (`HttpOnly`, `SameSite=lax`, configurable `Secure`), CSRF protection, 30-min idle timeout immune to `X-Background-Poll`, role guards, profile & password change | `test_unit_core.py` (10 passed) + `test_stage1_auth.py` (7 passed): TC-01..TC-05, TC-42, TC-43, TC-49. |
| **Stage 2: Inventory & Availability** | Admin areas, locations, nonnegative rates, typed Car/Motorcycle slots, deactivation/reactivation guards, attendant provisioning & area assignments, driver vehicle management & plate normalization (`ABC-123` = `ABC123`), live role-scoped availability search | `test_stage2_inventory.py` (6 passed): TC-06..TC-11, TC-13, TC-14, TC-33, TC-34, TC-40, TC-46. |
| **Stage 3: Reservations & Entry** | Immediate holds (default 15 min, configurable 5–60), live server countdown, owner cancel, expiry engine (sync + startup recovery + periodic sweep), `live_claims` mutual exclusion, attendant plate lookup, non-hijacking walk-in, reserved/walk-in entry, unique tickets & scoped lookup | `test_stage3_reservations_entry.py` (3 passed) + `verify_restart_persistence.py` (PASSED): TC-15..TC-23, TC-50. |
| **Stage 4: Checkout & Settlement** | Server-frozen idempotent checkout (`Awaiting Payment` keeping slot `Occupied`), exact started-hour PKR fee math (0, 1, 3599, 3600, 3601, 5400s), exact Cash / Simulated Digital (unique local ref, zero card/OTP fields) / Zero-Fee atomic payment, pre-commit crash rollback, printable receipts | `test_stage4_checkout.py` (8 passed): TC-12, TC-24..TC-29, TC-51, TC-52. |
| **Stage 5: Complete UI & Reporting** | Driver history & deduplicated in-app notifications (`mark read` / `mark all read`), attendant own-activity view, admin driver management, hold duration setting, local-date (`Asia/Karachi`) dashboard revenue, filterable records, reports separating period totals from live occupancy + optional CSV export, responsive React/TS UI | `test_stage5_reporting.py` (2 passed) + Vitest (`4/4` passed) + `tsc --noEmit` + `vite build` (806ms): TC-30..TC-32, TC-35..TC-39, TC-53, TC-54. |
| **Stage 6: Verification & Delivery** | Multi-threaded MySQL concurrency suite, 50-user NFR-01 load test, restart persistence check, timed NFR-08 backup & isolated restore drill, Chrome E2E across all 3 roles + 360px/1280px, `docs/DEMO.md`, `docs/USABILITY_WORKSHEET.md`, `README.md` | See Executed Test Summary below. |

---

## 2. Executed Test Summary (Honest Counts)

| Verification Suite | Command | Result |
|---|---|---|
| **Backend pytest (Stages 1–6 incl. real MySQL concurrency)** | `.\scripts\run_tests.ps1` | **40 passed, 0 failed** on `vpms_test_db` |
| **Frontend TypeScript + Vitest + Vite Build** | `npm run typecheck; npm test; npm run build` | **4 passed, 0 failed**; 0 TS errors; clean production bundle |
| **Restart Persistence & Startup Expiry Recovery** | `.\backend\.venv\Scripts\python.exe scripts\verify_restart_persistence.py` | **PASSED** (overdue hold expired automatically on restart; slot freed; deduplicated notice emitted) |
| **NFR-01 / TC-41 50-User Availability Load Test** | `.\backend\.venv\Scripts\python.exe scripts\load_test_nfr01.py --url http://127.0.0.1:8018 --users 50 --iterations 2` | **PASSED** — 200/200 requests (**100.00%**) ≤ 3s (target ≥ 95%); 0 errors; p50 `327.0 ms`, p95 `609.9 ms`, max `650.3 ms` |
| **NFR-08 / TC-48 Backup & Isolated Restore Drill** | `.\scripts\backup_db.ps1; .\scripts\restore_drill.ps1` | **PASSED** — Backup `0.27s` (`24.51 KB`), isolated restore + FK integrity check in `vpms_test_db`: **`1.08s`** (target ≤ 60 min / 3600s); 15 tables, 0 orphan rows |
| **Browser E2E & Responsive Check (TC-47 / NFR-07)** | `.\scripts\run_e2e.ps1` | **Google Chrome `159.0.8154.113`: PASSED** (all 3 roles + 360px & 1280px zero overflow, 0 page errors). **Microsoft Edge: Blocked** in sandbox (`crashpad TransactNamedPipe 0x6D`) — run locally outside sandbox. |

### RTM Status Breakdown (`docs/RTM.csv`, Zephyr Cycle `VPMS-R1`)
- **TC-01–TC-54 (54 total SRS test cases):** **52 Passed**, **1 Blocked** (`TC-47` awaiting local Microsoft Edge verification outside sandbox), **1 Not run** (`TC-44` human 5-driver / 5-attendant timed usability study).
- **Governance items:** `VPMS-55` (RTM Validation) and `VPMS-56` (Change Request Review) remain `Not run` pending formal team/instructor sign-off.

---

## 3. Encountered Issues & Resolutions

1. **`.local` TLD rejected by default `pydantic.EmailStr`:** Replaced with RFC-compliant `AppEmail` validator in `backend/app/schemas/common.py` so local development accounts (`admin@vpms.local`) validate cleanly while malformed emails are rejected.
2. **Sandbox proxy intercepting `127.0.0.1` in `httpx`:** Added `trust_env=False` to `httpx.Client` in `scripts/load_test_nfr01.py` and `scripts/verify_restart_persistence.py`.
3. **Multi-vehicle default selection in E2E:** Updated `frontend/e2e/run_e2e.mjs` to explicitly choose the driver's target Car vehicle (`ABC-123` / `XYZ-789`) when multiple vehicles exist.
4. **Microsoft Edge headless crashpad error inside sandbox (`0x6D`):** Chrome `159.0.8154.113` ran cleanly end-to-end; Edge launch was blocked by the Windows sandbox named pipe restriction and is honestly recorded as `Blocked` for local run via `.\scripts\run_e2e.ps1`.

---

## 4. Remaining Manual Checks (For Team / Instructor)

1. Run `.\scripts\run_e2e.ps1` locally in PowerShell to complete the automated **Microsoft Edge** check, and log interactive Chrome & Edge spot checks in `docs/USABILITY_WORKSHEET.md` (`TC-47` / `VPMS-47`).
2. Conduct the live 5-driver & 5-attendant timed usability study using `docs/USABILITY_WORKSHEET.md` (`TC-44` / `VPMS-44`).
3. Complete stakeholder/instructor review and update Jira issues `VPMS-1`–`VPMS-56` and Zephyr cycle `VPMS-R1` (`VPMS-55`, `VPMS-56`).
4. For any remote deployment beyond `localhost`, serve behind HTTPS and set `COOKIE_SECURE=true` in `.env` (`NFR-02`).
