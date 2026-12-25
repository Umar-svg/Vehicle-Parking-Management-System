# Vehicle Parking Management System (VPMS) — Entity Relationship Diagram (ERD) & Schema Reference

**Synchronized With:** `backend/alembic/versions/0001_initial_schema.py` and `backend/app/models/entities.py`  
**Database Engine:** MySQL 8.0 InnoDB (`CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci`)  
**Total Application Tables:** 14 (plus Alembic's `alembic_version` metadata table)  
**Timestamps & Currency:** All timestamps are stored as UTC `DATETIME(6)` and displayed in `Asia/Karachi` (`UTC+05:00`). Monetary amounts use exact `DECIMAL(10,2)` in PKR.

---

## 1. Visual Entity Relationship Diagram

![VPMS Database Entity Relationship Diagram](diagrams/fig04_erd.png)

```mermaid
erDiagram
    USERS ||--o{ USER_SESSIONS : "owns"
    USERS ||--o{ VEHICLES : "owns (nullable for walk-in)"
    USERS ||--o{ ATTENDANT_AREAS : "assigned to"
    USERS ||--o{ PARKING_RATES : "created_by"
    USERS ||--o{ SETTINGS : "updated_by"
    USERS ||--o{ RESERVATIONS : "books"
    USERS ||--o{ PARKING_SESSIONS : "entry_operator / exit_operator"
    USERS ||--o{ PAYMENTS : "recorded_by"
    USERS ||--o{ NOTIFICATIONS : "receives"

    PARKING_AREAS ||--o{ PARKING_RATES : "has versioned rates"
    PARKING_AREAS ||--o{ PARKING_SLOTS : "contains"
    PARKING_AREAS ||--o{ ATTENDANT_AREAS : "scopes"
    PARKING_AREAS ||--o{ RESERVATIONS : "referenced by"
    PARKING_AREAS ||--o{ PARKING_SESSIONS : "referenced by"
    PARKING_AREAS ||--o{ LIVE_CLAIMS : "scoped by"

    PARKING_SLOTS ||--o{ RESERVATIONS : "reserved via"
    PARKING_SLOTS ||--o{ PARKING_SESSIONS : "occupied by"
    PARKING_SLOTS ||--o| LIVE_CLAIMS : "unique active claim"

    VEHICLES ||--o{ RESERVATIONS : "reserved for"
    VEHICLES ||--o{ PARKING_SESSIONS : "parks in"
    VEHICLES ||--o| LIVE_CLAIMS : "unique active claim"

    PARKING_RATES ||--o{ PARKING_SESSIONS : "rate_id at entry"
    RESERVATIONS |o--o| PARKING_SESSIONS : "consumed by (0..1)"
    RESERVATIONS |o--o| LIVE_CLAIMS : "reservation claim (0..1)"

    PARKING_SESSIONS ||--|| PARKING_TICKETS : "issues 1 unique ticket"
    PARKING_SESSIONS ||--o| PAYMENTS : "settled by 0..1 payment"
    PARKING_SESSIONS |o--o| LIVE_CLAIMS : "session claim (0..1)"
```

---

## 2. Complete Table-by-Table Specification (Exact Migration Match)

### 2.1 `users`
Stores Drivers, Parking Attendants, and Administrators.

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `user_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique user identifier |
| `name` | `VARCHAR(120)` | NO | | Full name |
| `email` | `VARCHAR(255)` | NO | `UQ (uq_users_email)` | Lowercase unique login email |
| `phone` | `VARCHAR(32)` | YES | | Optional contact phone |
| `password_hash` | `VARCHAR(255)` | NO | | Salted Argon2id hash (never plaintext) |
| `role` | `ENUM('driver','attendant','admin')` | NO | | Fixed role controlling permissions |
| `is_active` | `BOOLEAN` | NO | Default `TRUE` | Active account flag (soft deactivation preserves history) |
| `created_at` | `DATETIME(6)` | NO | | UTC creation timestamp |
| `updated_at` | `DATETIME(6)` | NO | | UTC last modification timestamp |

### 2.2 `user_sessions`
Opaque server-side authentication sessions with CSRF token and 30-minute idle timeout tracking.

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `session_token_hash` | `CHAR(64)` | NO | `PK` | SHA-256 hash of HttpOnly cookie token |
| `user_id` | `BIGINT` | NO | `FK → users.user_id` (`RESTRICT`) | Session owner |
| `csrf_token` | `CHAR(64)` | NO | | Per-session anti-CSRF token verified on mutating calls |
| `created_at` | `DATETIME(6)` | NO | | UTC login timestamp |
| `last_activity_at` | `DATETIME(6)` | NO | | Enforces 30-min idle timeout (not refreshed by `X-Background-Poll: 1`) |
| `expires_at` | `DATETIME(6)` | NO | | Absolute session expiry cap (12 hours) |
| `revoked_at` | `DATETIME(6)` | YES | Index `(user_id, revoked_at)` | Set on logout, password change, timeout, or deactivation |

### 2.3 `vehicles`
Registered driver vehicles and walk-in vehicles (`owner_id IS NULL`).

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `vehicle_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique vehicle ID |
| `owner_id` | `BIGINT` | YES | `FK → users.user_id` (`RESTRICT`), Index `(owner_id, is_active)` | Driver owner (`NULL` for walk-in vehicles) |
| `plate_display` | `VARCHAR(32)` | NO | | Formatted display plate (e.g., `ABC-123`) |
| `plate_normalized` | `VARCHAR(32)` | NO | `UQ (uq_vehicles_plate_normalized)` | Uppercase alphanumeric identity (e.g., `ABC123`) |
| `vehicle_type` | `ENUM('car','motorcycle')` | NO | | Must match slot type |
| `is_active` | `BOOLEAN` | NO | Default `TRUE` | Soft deactivation flag (blocked while live claim exists) |
| `created_at` / `updated_at` | `DATETIME(6)` | NO | | UTC audit timestamps |

### 2.4 `parking_areas`
Configured parking facilities.

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `area_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique area ID |
| `name` | `VARCHAR(120)` | NO | `UQ (uq_parking_areas_name)` | Unique parking area name |
| `location` | `VARCHAR(255)` | NO | | Street / sector address |
| `is_active` | `BOOLEAN` | NO | Default `TRUE` | Deactivation blocked if any `live_claims` row exists in area |
| `created_at` / `updated_at` | `DATETIME(6)` | NO | | UTC audit timestamps |

### 2.5 `parking_rates`
Immutable versioned hourly rate history per area (ensures FR-12 and IR-06).

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `rate_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique rate version ID |
| `area_id` | `BIGINT` | NO | `FK → parking_areas.area_id` (`RESTRICT`), Index `(area_id, effective_at, rate_id)` | Target parking area |
| `hourly_rate` | `DECIMAL(10,2)` | NO | `CHECK (hourly_rate >= 0)` | Nonnegative PKR hourly rate |
| `effective_at` | `DATETIME(6)` | NO | | UTC timestamp when rate became active |
| `created_by` | `BIGINT` | YES | `FK → users.user_id` (`RESTRICT`) | Administrator who created rate |

### 2.6 `parking_slots`
Individual typed parking bays inside a parking area.

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `slot_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique slot ID |
| `area_id` | `BIGINT` | NO | `FK → parking_areas.area_id` (`RESTRICT`) | Parent parking area |
| `slot_number` | `VARCHAR(32)` | NO | `UQ (area_id, slot_number)` | Unique label inside the area (e.g., `A-01`) |
| `vehicle_type` | `ENUM('car','motorcycle')` | NO | Index `(area_id, vehicle_type, is_active)` | Allowed vehicle type |
| `is_active` | `BOOLEAN` | NO | Default `TRUE` | Unclaimed slots only may be deactivated; reactivated only in active areas |
| `created_at` / `updated_at` | `DATETIME(6)` | NO | | UTC audit timestamps |

### 2.7 `attendant_areas`
Many-to-many assignment table scoping which parking areas each attendant is permitted to operate.

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `user_id` | `BIGINT` | NO | `PK`, `FK → users.user_id` (`RESTRICT`) | Attendant user |
| `area_id` | `BIGINT` | NO | `PK`, `FK → parking_areas.area_id` (`RESTRICT`) | Assigned parking area |
| `assigned_at` | `DATETIME(6)` | NO | | UTC assignment timestamp |

### 2.8 `settings`
System-wide configurable key-value policies (e.g., `reservation_hold_minutes`, default `15`, allowed `5–60`).

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `setting_key` | `VARCHAR(64)` | NO | `PK` | Setting identifier |
| `setting_value` | `VARCHAR(255)` | NO | | Stored value |
| `updated_at` | `DATETIME(6)` | NO | | UTC last updated time |
| `updated_by` | `BIGINT` | YES | `FK → users.user_id` (`RESTRICT`) | Administrator who updated setting |

### 2.9 `reservations`
Immediate slot holds placed by drivers (includes immutable historical snapshots per IR-06).

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `reservation_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique reservation ID |
| `reference` | `VARCHAR(32)` | NO | `UQ (uq_reservations_reference)` | Human-readable code (e.g., `RES-00001`) |
| `user_id` | `BIGINT` | NO | `FK → users.user_id`, Index `(user_id, status)` | Driver who placed booking |
| `vehicle_id` | `BIGINT` | NO | `FK → vehicles.vehicle_id` | Reserved vehicle |
| `slot_id` | `BIGINT` | NO | `FK → parking_slots.slot_id` | Reserved slot |
| `area_id` | `BIGINT` | NO | `FK → parking_areas.area_id`, Index `(area_id, status)` | Parking area |
| `confirmed_at` | `DATETIME(6)` | NO | | Server confirmation time (UTC) |
| `expires_at` | `DATETIME(6)` | NO | Index `(status, expires_at)` | Server hold expiry time (UTC) |
| `status` | `ENUM('confirmed','cancelled','expired','consumed')` | NO | | Lifecycle status |
| `closed_at` | `DATETIME(6)` | YES | | UTC time booking ended |
| `area_name_snapshot`, `area_location_snapshot`, `slot_number_snapshot`, `vehicle_plate_snapshot`, `vehicle_type_snapshot` | `VARCHAR` / `ENUM` | NO | | Preserved historical labels (IR-06) |

### 2.10 `parking_sessions`
Active, awaiting-payment, and completed parking stays with immutable rate and location snapshots.

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `session_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique session ID |
| `vehicle_id` | `BIGINT` | NO | `FK → vehicles.vehicle_id`, Index `(vehicle_id, status)` | Parked vehicle |
| `slot_id` | `BIGINT` | NO | `FK → parking_slots.slot_id` | Assigned slot |
| `area_id` | `BIGINT` | NO | `FK → parking_areas.area_id`, Index `(area_id, status)` | Parking area |
| `rate_id` | `BIGINT` | NO | `FK → parking_rates.rate_id` | Rate row active at entry |
| `reservation_id` | `BIGINT` | YES | `UQ`, `FK → reservations.reservation_id` | Consumed reservation (if reserved arrival) |
| `entry_operator_id` | `BIGINT` | NO | `FK → users.user_id` | Attendant who checked vehicle in |
| `exit_operator_id` | `BIGINT` | YES | `FK → users.user_id` | Attendant who froze checkout |
| `entry_time` | `DATETIME(6)` | NO | Index `(entry_time)` | Server UTC entry timestamp |
| `checkout_time` | `DATETIME(6)` | YES | | Immutable frozen first checkout UTC timestamp |
| `hourly_rate_snapshot` | `DECIMAL(10,2)` | NO | | Saved PKR hourly rate at entry (immune to later edits) |
| `area_name_snapshot`, `area_location_snapshot`, `slot_number_snapshot`, `vehicle_plate_snapshot`, `vehicle_type_snapshot` | `VARCHAR` / `ENUM` | NO | | Immutable historical details (IR-06) |
| `duration_seconds` | `INT` | YES | | Frozen elapsed seconds (`checkout_time - entry_time`) |
| `billed_hours` | `INT` | YES | | Started hours (`0` if 0s, else `ceil(duration_seconds / 3600)`) |
| `fee_amount` | `DECIMAL(10,2)` | YES | | Frozen payable fee (`hourly_rate_snapshot × billed_hours`) |
| `status` | `ENUM('active','awaiting_payment','completed')` | NO | | Session lifecycle state |
| `completed_at` | `DATETIME(6)` | YES | | UTC completion timestamp (set atomically with payment) |

### 2.11 `parking_tickets`
Exactly one unique parking ticket per parking session.

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `ticket_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique ticket ID |
| `session_id` | `BIGINT` | NO | `UQ`, `FK → parking_sessions.session_id` | One-to-one link to session |
| `reference` | `VARCHAR(32)` | NO | `UQ` | Human-readable unique ticket code (e.g., `TKT-00001`) |
| `issued_at` | `DATETIME(6)` | NO | | Server UTC issuance timestamp |

### 2.12 `payments`
Single full settlement record per completed parking session (no real gateway, cards, or OTPs).

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `payment_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique payment ID |
| `session_id` | `BIGINT` | NO | `UQ`, `FK → parking_sessions.session_id` | Enforces at most one payment per session (IR-04) |
| `recorded_by` | `BIGINT` | NO | `FK → users.user_id` | Attendant who recorded settlement |
| `amount` | `DECIMAL(10,2)` | NO | `CHECK (amount >= 0)` | Exact settled PKR amount |
| `method` | `ENUM('cash','simulated_digital','zero_fee')` | NO | | Payment method |
| `local_reference` | `VARCHAR(64)` | YES | `UQ` | Required unique local ref for `simulated_digital`; `NULL` otherwise |
| `paid_at` | `DATETIME(6)` | NO | Index `(paid_at)` | Server UTC payment timestamp (filtered in `Asia/Karachi` for revenue) |

### 2.13 `live_claims`
Mutual-exclusion lock table guaranteeing at most one live reservation OR live parking session per vehicle and per slot simultaneously (DR-02, NFR-05, IR-02).

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `claim_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Claim row ID |
| `vehicle_id` | `BIGINT` | NO | `UQ`, `FK → vehicles.vehicle_id` | Prevents double-booking/double-entry of same vehicle |
| `slot_id` | `BIGINT` | NO | `UQ`, `FK → parking_slots.slot_id` | Prevents double-booking/double-allocation of same slot |
| `area_id` | `BIGINT` | NO | `FK → parking_areas.area_id`, Index `(area_id)` | Fast area deactivation guard check |
| `claim_type` | `ENUM('reservation','session')` | NO | | Claim kind |
| `reservation_id` | `BIGINT` | YES | `UQ`, `FK → reservations.reservation_id` | Set iff `claim_type = 'reservation'` |
| `session_id` | `BIGINT` | YES | `UQ`, `FK → parking_sessions.session_id` | Set iff `claim_type = 'session'` |
| `created_at` | `DATETIME(6)` | NO | | UTC creation timestamp |
| **Table Check** | `CHECK` | — | `ck_live_claims_live_claims_exactly_one` | `(claim_type='reservation' AND reservation_id IS NOT NULL AND session_id IS NULL) OR (claim_type='session' AND session_id IS NOT NULL AND reservation_id IS NULL)` |

### 2.14 `notifications`
Deduplicated in-app driver notifications (SR-04, FR-31, FR-32).

| Column | Type | Null | Key / Constraint | Purpose |
|---|---|---|---|---|
| `notice_id` | `BIGINT AUTO_INCREMENT` | NO | `PK` | Unique notice ID |
| `user_id` | `BIGINT` | NO | `FK → users.user_id`, Index `(user_id, created_at)` | Recipient driver |
| `event_key` | `VARCHAR(120)` | NO | `UQ` | Deduplication key (e.g., `reservation_expired:12`) |
| `event_type` | `ENUM('reservation_confirmed','reservation_cancelled','reservation_expired','parking_completed')` | NO | | Notification category |
| `message` | `VARCHAR(500)` | NO | | Plain-English message |
| `is_read` | `BOOLEAN` | NO | Default `FALSE` | Read status |
| `created_at` | `DATETIME(6)` | NO | | UTC creation timestamp |
| `read_at` | `DATETIME(6)` | YES | | UTC timestamp when marked read |

---

## 3. Reconciliation With Original SRS v0.3 Figure 9

| Difference | Original SRS v0.3 Figure 9 | Synchronized Implementation & SRS v0.4 |
|---|---|---|
| `reservations` columns | Omitted `user_id` and `reference` on ERD diagram even though Section 3.7 and FR-16 required them | Added `user_id` (FK), `reference` (UQ), `area_id` (FK), `closed_at`, and immutable snapshot columns |
| Concurrency enforcement | Not explicitly modeled as a table | Added `live_claims` table with `UQ(vehicle_id)`, `UQ(slot_id)`, and XOR `CHECK` constraint |
| Authentication sessions | Not drawn on Figure 9 | Added `user_sessions` table supporting opaque HttpOnly cookies, CSRF tokens, and 30-min idle timeout |
| Historical preservation (IR-06) | Implied conceptually | Enforced via explicit `*_snapshot` columns on `reservations` and `parking_sessions` plus `ON DELETE RESTRICT` foreign keys |
