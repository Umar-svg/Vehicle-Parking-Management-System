# VPMS — 5-Minute Live Demonstration Guide

**Jira Project:** `VPMS` (`VPMS-1`..`VPMS-56`) · **Zephyr Cycle:** `VPMS-R1`  
**Local URLs:** Frontend `http://localhost:5173` · Backend API `http://localhost:8000/api/health` · OpenAPI `http://localhost:8000/api/docs`

---

## 1. Pre-Demo Reset & Startup (Disposable Data Only)

Reset only disposable demo data in `vpms_db` and seed the reproducible 90-minute scenario:

```powershell
# Run from the repository root
.\scripts\reset_demo_db.ps1 -ConfirmReset -With90MinScenario
.\scripts\start_all.ps1
```

### Seeded Sample Accounts

Passwords are read strictly from your local `.env` file (`ADMIN_SEED_PASSWORD` and `DEMO_SEED_PASSWORD`) and are never printed or hardcoded.

| Role | Email | Password Source | Seeded Scope / Vehicles |
|---|---|---|---|
| **Administrator** | `admin@vpms.local` | `ADMIN_SEED_PASSWORD` in `.env` | Full access to all areas (`Central Parking`, `West Plaza Parking`), rates, slots, accounts, records, reports |
| **Attendant** | `attendant@vpms.local` | `DEMO_SEED_PASSWORD` in `.env` | Assigned strictly to **Central Parking** only (`West Plaza Parking` access denied) |
| **Driver 1** | `driver1@vpms.local` | `DEMO_SEED_PASSWORD` in `.env` | Car `ABC-123` (`ABC123`), Motorcycle `MTR-404` (`MTR404`) |
| **Driver 2** | `driver2@vpms.local` | `DEMO_SEED_PASSWORD` in `.env` | Car `XYZ-789` (`XYZ789`) — pre-entered 90 min ago on Central Parking `A-04` at PKR 100/hr (`--with-90min-scenario`) |

---

## 2. Five-Minute Walkthrough Script

### Minute 1 — Driver Registration / Login, Availability Search & Immediate Reservation (P-01, P-02)
1. Open `http://localhost:5173` and sign in as `driver1@vpms.local`.
2. On **Find Parking**, select vehicle `ABC-123 (Car)`, search `"Central"` with type `Car`.
3. Observe **Central Parking** (`PKR 100.00/hr`, live `Available` / `Reserved` / `Occupied` / `Inactive` counts).
4. Click **View Slots** → reserve **Slot `A-01`**.
   - **Expected:** Booking `RES-00001` confirmed immediately with server-synced 15-minute countdown (`15:00`); `A-01` changes to **Reserved**; in-app confirmation notice created under **Notifications**.
5. Log out.

### Minute 2 — Attendant Reserved Arrival & Walk-in Entry (P-04)
1. Sign in as `attendant@vpms.local` (note the dropdown shows **Central Parking** only — restricted per FR-33/FR-04).
2. In **Vehicle Entry**, search `abc 123` (demonstrates plate normalization `ABC123`).
   - **Expected:** Verified match for `RES-00001` on Slot `A-01`.
3. Click **Confirm Entry & Issue Ticket**.
   - **Expected:** Unique ticket (e.g., `TKT-00002`) opens in printable modal; `RES-00001` is consumed; `A-01` changes from **Reserved** to **Occupied**; rate snapshot saved as `PKR 100.00/hr`.
4. Search an unknown plate `WLK-901`, register it as a **Walk-in Car**, pick free slot `A-02`, and issue a second unique ticket.

### Minute 3 — Reproducible 90-Minute Checkout & Simulated Digital Settlement (P-05)
1. In **Live Sessions**, locate `XYZ789` on Slot `A-04` (entered 90 minutes ago at `PKR 100.00/hr`).
2. Click **Checkout**.
   - **Expected:** Server freezes checkout time, marks session **Awaiting Payment**, calculates **90 min → 2 started hours × PKR 100 = PKR 200.00**, and keeps Slot `A-04` **Occupied**!
   - Click **Settle Payment** again to verify the frozen checkout time and PKR 200.00 fee do **not** change (FR-24 / IR-04).
3. Select **Simulated Digital (Local Reference Only)**, enter amount `200.00` and unique local reference `DEMO-DIG-01`, and click **Record Payment**.
   - **Expected:** Printable receipt displays **Simulated Digital (Local Reference Only)**, `DEMO-DIG-01`, `PKR 200.00`; session becomes **Completed**; Slot `A-04` becomes **Available** immediately.
4. Log out.

### Minute 4 — Administrator Controls, Rate Protection & Reports (P-03)
1. Sign in as `admin@vpms.local`.
2. On **Dashboard**, verify live slot counts and today's paid revenue (`PKR 200.00`, filtered by `Asia/Karachi` payment date).
3. Go to **Areas & Slots** → select **Central Parking** → change hourly rate to `150.00`.
   - **Expected:** Open sessions (`ABC123`, `WLK901`) and completed receipt (`XYZ789`) retain `PKR 100.00/hr` (FR-12 / IR-06).
4. Go to **Reports** → click **Generate Report** → show separated **Period Totals** (Entries, Completions, Cash vs. Simulated Digital Paid Revenue) and **Current Live Occupancy** → click **Export CSV** (Could-have).

### Minute 5 — Failure & Conflict Demonstrations (Inverse Requirements)
1. **Live-claim deactivation guard (FR-09 / FR-11):** On **Areas & Slots**, attempt to deactivate **Central Parking** while `ABC123` is parked → **Expected:** Blocked with 409 conflict message; state unchanged.
2. **Unauthorized route guard (FR-04 / IR-01):** Log in as `driver1@vpms.local` and navigate directly to `/admin` → **Expected:** Access Denied; direct API calls to `/api/admin/dashboard` return `403 Forbidden`.
3. **Underpayment & duplicate reference guard (FR-27 / IR-04):** As attendant, attempt paying `150.00` on a `200.00` session or reusing `DEMO-DIG-01` → **Expected:** Rejected with clear inline validation error; slot remains occupied until valid full payment.
4. **In-app notifications & history (FR-30–32):** Log in as `driver2@vpms.local` → view **History** receipt for `XYZ789` and mark the completion notice read in **Notifications**.
