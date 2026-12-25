# Software Requirements Specification (SRS)
# Vehicle Parking Management System (VPMS)

**Version:** 0.4 — Synchronized & Plain-English Edition  
**Date:** 2026-12-25  
**Course:** Software Requirements Engineering (SRE) — End-Semester Project  
**Baseline Preserved Untouched:** `Vehicle_Parking_Management_System_SRS_Semester_Project.docx` (Version 0.3)  
**Jira Project Key:** `VPMS` (`VPMS-1` through `VPMS-56`)  
**Zephyr Test Cycle:** `VPMS-R1` (`TC-01` through `TC-54`)  

---

## Document Control & Revision Summary

| Version | Date | Status | Summary of Changes |
|---|---|---|---|
| **0.3** | Prior Semester Baseline | Preserved Untouched | Original approved project SRS (`Vehicle_Parking_Management_System_SRS_Semester_Project.docx`). Kept completely unchanged for audit traceability. |
| **0.4** | 2026-12-25 | Synchronized with Software | Rewrote every requirement in simple, beginner-friendly English without changing approved IDs or technical meaning; added the dedicated Parking Attendant Dashboard (`/attendant`) and Profile (`/attendant/profile`) module; synchronized all 12 figures and the 14-table ERD with the actual React + FastAPI + MySQL 8 implementation; documented exact honest verification status; placed unapproved `NFR-09`, `NFR-10`, and `NFR-11` in Appendix A (*Proposed Additions — Pending Approval*). |

---

## 1. Introduction

### 1.1 Project Purpose
This document explains, in plain and clear English, what the **Vehicle Parking Management System (VPMS)** does, who uses it, what rules it enforces, and what limits it has. It is written so that both non-technical readers (such as parking managers or stakeholders) and technical readers (developers, testers, and instructors) can read every requirement and verify it directly against the working software.

### 1.2 Project Scope
VPMS is a browser-based web application for managing day-to-day parking operations across one or more parking areas. It replaces manual paper registers and informal verbal checks with one shared relational database.

Specifically, VPMS supports:
- **Drivers** registering accounts, saving their vehicles, searching live parking availability, reserving an available slot for an immediate short hold, cancelling their own hold, viewing their active tickets and receipts, reading in-app notifications, and checking their parking history.
- **Parking Attendants** viewing their dedicated dashboard and personal profile, inspecting live slots in their assigned parking areas, looking up arriving vehicles, registering walk-in vehicles, verifying reservations, checking vehicles into slots, issuing unique digital tickets, processing checkout, calculating parking fees automatically, recording cash or simulated digital or zero-fee payments, displaying printable receipts, and viewing their own activity records.
- **Administrators** setting up parking areas, slots, and hourly rates, creating and managing attendant accounts and their assigned areas, managing eligible driver accounts, configuring how long a reservation hold lasts, monitoring live dashboards and daily revenue, searching historical records, and generating on-screen reports (with optional CSV export).

VPMS is strictly a **local web application** (optionally shared over a temporary HTTPS tunnel for testing). It does **not** connect to real banks, payment cards, OTP services, physical parking sensors, automated boom barriers, number-plate cameras, GPS trackers, SMS/email gateways, or native mobile apps.

### 1.3 Project Objectives
1. Prevent double-booking and slot conflicts by guaranteeing that one parking slot and one vehicle can hold at most one active reservation or parking session at a time.
2. Calculate parking durations and Pakistani Rupee (PKR) fees consistently on the server using the hourly rate saved when the vehicle entered.
3. Enforce strict role-based security so each user only sees and changes data they are allowed to access.
4. Keep completed parking tickets, sessions, fees, and receipts permanently accurate even if rates, area names, or accounts change later.
5. Maintain full traceability between every approved requirement, software screen, API endpoint, database table, and executed test case.

### 1.4 Stakeholders
- **Drivers (Vehicle Owners / Students / Visitors):** Want to see real available spaces before arriving, hold a slot briefly, and view clear tickets, receipts, and history.
- **Parking Attendants (Gate / Lot Operators):** Need a fast, clear screen for their assigned areas so they can check vehicles in, calculate fees without manual math errors, and collect payments accurately.
- **Parking Administrators / Facility Managers:** Need reliable area/slot/rate controls, attendant assignment controls, daily revenue totals, and usage reports.
- **Project Instructor / Evaluators:** Review whether the software, diagrams, database, tests, and SRS agree honestly.

### 1.5 User Roles
1. **Driver (`driver`):** A vehicle owner who creates their own account. Can manage their own profile, password, and vehicles, search active parking areas, make and cancel reservations, and view only their own tickets, receipts, history, and in-app notifications.
2. **Parking Attendant (`attendant`):** An operations staff member created by an Administrator and assigned to one or more active parking areas. Has a dedicated **Attendant Dashboard** (`/attendant`) and **Attendant Profile** (`/attendant/profile`) plus operations pages for vehicle lookup, walk-in registration, reservation check-in, slot grid viewing, checkout, payment settlement, receipts, and personal activity history—strictly limited to their currently assigned parking areas.
3. **Administrator (`admin`):** A facility manager using a securely configured administrator account. Manages parking areas, slots, hourly rates, attendant accounts and area assignments, eligible driver accounts, reservation hold duration, live dashboard metrics, record search, and summary reports.

### 1.6 Definitions and Abbreviations
- **Active Claim (`live_claims`):** A single database lock record showing that a specific vehicle and a specific parking slot are currently tied up by either a live reservation or a live parking session.
- **Awaiting Payment:** The stage after an attendant checks out a vehicle, where the exit time and fee are frozen, but payment has not yet been recorded. The parking slot remains **Occupied** until payment succeeds.
- **CSRF (Cross-Site Request Forgery) Protection:** A security token (`X-CSRF-Token`) required on every state-changing request so another website cannot trick a logged-in user's browser into making unauthorized changes.
- **Immediate Hold (Reservation):** A short-term booking that reserves a slot starting right now until a server-calculated expiry time (default 15 minutes; configurable between 5 and 60 minutes).
- **Normalized Plate Number:** A vehicle registration plate converted to uppercase letters and digits with spaces and hyphens removed (for example, `ABC-123` and `abc 123` both become `ABC123`) so the same vehicle cannot be registered twice under slightly different formatting.
- **PKR:** Pakistani Rupees, stored to exactly two decimal places (`DECIMAL(10,2)`).
- **PKT (`Asia/Karachi`, UTC+05:00):** Pakistan Standard Time, used to display timestamps and group daily dashboard revenue and reports.
- **RBAC (Role-Based Access Control):** Security checks on the server that verify a user's role, ownership, and assigned areas before allowing any action.
- **Simulated Digital Payment:** A local non-gateway digital payment entry where the attendant types a unique local reference code (such as a manual transfer slip ID) without connecting to any bank or storing card/OTP data.
- **Started-Hour Billing:** Charging for each hour or part of an hour that has begun. Specifically, `0` seconds = `0` hours (`PKR 0.00`), `1` to `3600` seconds = `1` hour, `3601` to `7200` seconds = `2` hours, and so on (`ceil(duration_seconds / 3600)`).
- **Walk-In Vehicle:** A vehicle arriving at a parking area without an existing reservation. If it is not yet in the system, the attendant can register it without an owner account (`owner_id = NULL`).

---

## 2. Overall System Description

### 2.1 System Context
VPMS sits at the center of three authorized human user roles—Driver, Parking Attendant, and Administrator—communicating over standard web browsers. No external hardware or third-party payment/messaging services are connected, as shown in **Figure 1**.

![Figure 1 — VPMS System Context Diagram](diagrams/fig01_system_context.png)
*Figure 1 — VPMS System Context Diagram showing the three human actors, primary data flows, and explicit out-of-scope boundaries.*

### 2.2 Use Case Overview
All 16 core use cases (`UC-01` through `UC-16`), including the dedicated Parking Attendant Dashboard and Profile module, are mapped to their authorized roles in **Figure 2**.

![Figure 2 — Synchronized Use Case Diagram](diagrams/fig02_use_cases.png)
*Figure 2 — Synchronized Use Case Diagram (`UC-01` through `UC-16`) reflecting actual role permissions.*

### 2.3 System Architecture
VPMS is built as a **modular monolith** consisting of:
1. **Client Browser:** Modern Chrome or Microsoft Edge running the React 19 + TypeScript single-page application (responsive at 360 px mobile width and 1280 px desktop width).
2. **Frontend Server / Reverse Proxy (Vite 6 on `localhost:5173`):** Serves the React UI and forwards `/api/*` requests to the local backend while preserving `X-Forwarded-Proto` headers when accessed via an optional HTTPS tunnel.
3. **Backend API Server (FastAPI on `127.0.0.1:8000`):** Handles authentication, CSRF verification, role/ownership/area checks, business rules, atomic database transactions, startup expiry recovery, and a 30-second periodic reservation expiry sweep.
4. **Relational Database (MySQL 8.0 InnoDB on `127.0.0.1:3306`):** Stores all 14 tables under a dedicated least-privilege database user (`vpms_app`), separated into `vpms_db` (development/demo) and `vpms_test_db` (automated testing). MySQL is never exposed to the public internet.

**Figure 3** shows the exact runtime architecture.

![Figure 3 — VPMS Modular Monolith System Architecture](diagrams/fig03_architecture.png)
*Figure 3 — VPMS Modular Monolith System Architecture matching the actual runtime stack.*

### 2.4 Data Flow Overview
**Figure 4** (Section 10) details the 14 database tables, and **Figure 5** summarizes how user actions flow through the six core software processes (`1.0` to `6.0`) into the six logical data store groups (`D1`–`D6`).

![Figure 5 — VPMS Data Flow Diagram (Level 1)](diagrams/fig05_dfd.png)
*Figure 5 — Level 1 Data Flow Diagram mapping core VPMS processes to the actual MySQL tables.*

### 2.5 Role-Specific Activity Workflows
To make daily operations easy to understand for every user group, **Figures 6, 7, and 8** illustrate the exact end-to-end activity paths for Drivers, Parking Attendants, and Administrators.

![Figure 6 — Driver Activity Diagram](diagrams/fig06_driver_activity.png)
*Figure 6 — Driver Activity Diagram from registration and vehicle management to reservation, cancellation, check-in, and history.*

![Figure 7 — Parking Attendant Activity Diagram](diagrams/fig07_attendant_activity.png)
*Figure 7 — Parking Attendant Activity Diagram including the dedicated Attendant Dashboard (`/attendant`) and Attendant Profile (`/attendant/profile`).*

![Figure 8 — Administrator Activity Diagram](diagrams/fig08_admin_activity.png)
*Figure 8 — Administrator Activity Diagram covering inventory, accounts, hold duration settings, records, and reports.*

---

## 3. Functional Requirements (FR-01 to FR-40)

Every approved Functional Requirement from SRS v0.3 is preserved with its exact ID and Jira key (`VPMS-1`–`VPMS-40`), rewritten in plain, clear, testable English.

### 3.1 Authentication, Access Control & User Accounts

- **FR-01 (`VPMS-1`, Must):** The system shall allow a new Driver to create an account using a full name, a unique email address, an optional phone number, and a password of at least 8 characters. The system shall reject duplicate emails and shall never let a self-registering user pick the Attendant or Administrator role.
- **FR-02 (`VPMS-2`, Must):** The system shall verify a user's email address and password when they log in, reject wrong credentials or inactive accounts, and send active users to the home screen matching their role (Driver, Parking Attendant, or Administrator).
- **FR-03 (`VPMS-3`, Must):** The system shall allow any logged-in user to log out securely by ending their session on the server and clearing their login cookie so the old session can no longer be used.
- **FR-04 (`VPMS-4`, Must):** The system shall check the logged-in user's role, data ownership, and assigned parking areas on the server for every protected request, allowing access only to features and records permitted for that user.
- **FR-05 (`VPMS-5`, Should):** The system shall allow a Driver to view and update their own name and phone number, allow a Parking Attendant to view their dedicated profile (name, email, phone, role, status, and assigned parking areas) while keeping account identity and area assignments managed by the Administrator, and allow any logged-in user (Driver, Attendant, or Administrator) to change their own password only after entering their current password correctly.

### 3.2 Vehicle Management

- **FR-06 (`VPMS-6`, Must):** The system shall allow a Driver to register their own vehicle—and allow a Parking Attendant to register a walk-in vehicle—by entering its registration plate number and vehicle type (`Car` or `Motorcycle`). The system shall normalize plates by removing spaces and hyphens and uppercasing letters (so `ABC-123` and `abc 123` are treated as the same plate `ABC123`), reject duplicate plates, and never let a walk-in entry take ownership of an already registered vehicle.
- **FR-07 (`VPMS-7`, Should):** The system shall allow a Driver to edit or deactivate their own vehicle only when that vehicle does not currently have an active reservation or an active/unpaid parking session.

### 3.3 Parking Areas, Slots & Hourly Rates (Administrator)

- **FR-08 (`VPMS-8`, Must):** The system shall allow an Administrator to create a parking area with a unique name, a physical location description, and a starting hourly rate in PKR that is `0.00` or greater.
- **FR-09 (`VPMS-9`, Must):** The system shall allow an Administrator to edit a parking area's name or location and to activate or deactivate an area, except that the system shall block deactivating any area that currently has an active reservation or an active/unpaid parking session. Inactive areas shall be hidden from Drivers.
- **FR-10 (`VPMS-10`, Must):** The system shall allow an Administrator to add parking slots inside a parking area with a slot number that is unique within that area and a vehicle type (`Car` or `Motorcycle`).
- **FR-11 (`VPMS-11`, Must):** The system shall allow an Administrator to edit an unclaimed slot (available or inactive) and to deactivate or reactivate slots. The system shall block deactivating a reserved or occupied slot, and shall block reactivating a slot while its parent parking area is inactive.
- **FR-12 (`VPMS-12`, Must):** The system shall allow an Administrator to update a parking area's hourly rate to any non-negative PKR amount (`>= 0.00`). The new rate shall apply only to future vehicle entries and shall never change the rate already saved for open or past parking sessions.

### 3.4 Live Availability & Search

- **FR-13 (`VPMS-13`, Must):** The system shall display live slot statuses (`Available`, `Reserved`, `Occupied`, or `Inactive`) and accurate slot counts calculated directly from the database after expiring any overdue reservations. Drivers see active areas, Attendants see their assigned areas, and Administrators see all areas.
- **FR-14 (`VPMS-14`, Must):** The system shall allow a Driver to search active parking areas by area name or location keyword and filter by vehicle type (`Car` or `Motorcycle`), showing each area's current hourly rate and live available slot count.

### 3.5 Immediate Parking Reservations

**Figure 9** shows the exact transactional flow and database lock order used for reservations (`FR-15`–`FR-18`).

![Figure 9 — Transactional Reservation Workflow](diagrams/fig09_reservation_workflow.png)
*Figure 9 — Transactional Reservation Workflow showing deterministic row-locking and single-commit `live_claims` protection.*

- **FR-15 (`VPMS-15`, Must):** The system shall allow a Driver to reserve one currently available slot in an active parking area for one of their own active vehicles of the matching type (`Car` or `Motorcycle`). The system shall not allow two vehicles to reserve the same slot at the same time, and shall not allow one vehicle to hold more than one active reservation or parking session at the same time.
- **FR-16 (`VPMS-16`, Must):** The system shall assign every confirmed reservation a unique reference code (such as `RES-00001`), record its confirmation time and server-calculated expiry time, and allow the owning Driver (and Administrators) to view the reservation's status, slot, area, and remaining hold countdown.
- **FR-17 (`VPMS-17`, Must):** The system shall allow the owning Driver to cancel their own `Confirmed` reservation before it expires. Upon cancellation, the system shall immediately free the parking slot and record a cancellation notice. Already cancelled, expired, or checked-in reservations shall not be cancellable.
- **FR-18 (`VPMS-18`, Must):** The system shall automatically expire any `Confirmed` reservation once the server time reaches or passes its expiry time (`now >= expires_at`), release the held slot back to `Available`, and create one in-app expiry notification without duplicates. Expiry shall run before availability/entry checks, during periodic background sweeps, and automatically when the server restarts.

### 3.6 Vehicle Entry & Digital Ticketing (Parking Attendant)

**Figure 10** illustrates both Vehicle Entry (`FR-19`–`FR-23`) and Checkout Freeze (`FR-24`–`FR-26`).

![Figure 10 — Vehicle Entry, Ticketing & Server Checkout Freeze Workflow](diagrams/fig10_entry_checkout_workflow.png)
*Figure 10 — Vehicle Entry & Ticketing (left) and Server-Side Checkout Freeze (right).*

- **FR-19 (`VPMS-19`, Must):** The system shall allow a Parking Attendant working in an assigned active parking area to look up an arriving vehicle by its registration plate number (normalized automatically) and, if the plate is not found, register it as a walk-in vehicle with its vehicle type (`Car` or `Motorcycle`).
- **FR-20 (`VPMS-20`, Must):** When looking up or checking in a vehicle, the system shall check whether that vehicle has a valid, unexpired `Confirmed` reservation in the attendant's selected parking area. Expired or cancelled reservations shall be ignored, and if the vehicle holds a live reservation or session in a different parking area, walk-in entry shall be blocked with a clear conflict message.
- **FR-21 (`VPMS-21`, Must):** The system shall allow a Parking Attendant in an assigned active area to record a vehicle's entry into either its reserved slot (marking the reservation `Consumed`) or an available compatible slot (for a walk-in). In one atomic database transaction, the system shall record the server entry time, save a snapshot of the area's current hourly rate, area name, location, slot number, and plate, and mark the slot `Occupied`.
- **FR-22 (`VPMS-22`, Must):** Whenever a vehicle entry succeeds, the system shall automatically create exactly one unique digital parking ticket (such as `TKT-00001`) linked to that parking session. If the entry fails or is rejected, no orphan ticket shall be created.
- **FR-23 (`VPMS-23`, Must):** The system shall allow authorized users to retrieve a parking session and its ticket by ticket reference or vehicle plate: a Driver may view only their own vehicle's ticket/session, an Attendant may view sessions only in their assigned areas, and an Administrator may view any session.

### 3.7 Checkout, Fee Calculation, Payment Settlement & Receipts

**Figure 11** details the atomic payment settlement and rollback rules (`FR-27`–`FR-29`).

![Figure 11 — Atomic Payment Settlement & Rollback Workflow](diagrams/fig11_payment_workflow.png)
*Figure 11 — Atomic Payment Settlement & Rollback Workflow enforcing exact full payment and zero external gateways.*

- **FR-24 (`VPMS-24`, Must):** The system shall allow a Parking Attendant in the vehicle's assigned area to initiate checkout for an active parking session. On the first checkout request, the system shall freeze the server exit time and change the session status to `Awaiting Payment`, while keeping the parking slot `Occupied` until payment is settled. Repeated checkout clicks on the same session shall return the exact same frozen exit time and fee without changing them.
- **FR-25 (`VPMS-25`, Must):** At checkout freeze, the system shall calculate the parking duration in whole seconds strictly using the server's clock (`checkout_time - entry_time`, floored at `0` seconds), ignoring any browser or client device clock.
- **FR-26 (`VPMS-26`, Must):** At checkout freeze, the system shall calculate the total parking fee in PKR using the hourly rate saved on that session at entry time and started-hour billing: `0` seconds costs `PKR 0.00`; any duration greater than `0` seconds is billed as `ceil(duration_seconds / 3600) × saved_hourly_rate`.
- **FR-27 (`VPMS-27`, Must):** The system shall allow a Parking Attendant to record one full payment for an `Awaiting Payment` session using only three supported settlement modes: `Cash`, `Simulated Digital` (requiring a unique local reference code), or explicit `Zero-Fee` settlement when the payable amount is `PKR 0.00`. Partial payments, wrong amounts, duplicate digital references, and any card/OTP fields shall be rejected.
- **FR-28 (`VPMS-28`, Must):** When payment validation passes, the system shall save the payment record, mark the parking session `Completed`, release the parking slot back to `Available`, and create a completion notice for a registered Driver inside one atomic database transaction. If any step fails, the entire transaction shall roll back so the slot stays `Occupied` and no partial payment is saved. Duplicate payments on a completed session shall always be blocked.
- **FR-29 (`VPMS-29`, Should):** After a session is settled, the system shall generate a clear, printable payment receipt displaying the ticket reference, vehicle plate, area, slot, entry and checkout times, billed duration, saved hourly rate, total amount paid in PKR, payment time, and payment method—explicitly labeling simulated digital settlements as **"Simulated Digital (Local Reference)"**. Unauthorized users shall not be able to view another user's receipt.

### 3.8 History, Activity & In-App Notifications

- **FR-30 (`VPMS-30`, Should):** The system shall provide a Driver with their own personal parking history (past and current tickets, sessions, and receipts) and provide a Parking Attendant with a dedicated **Attendant Dashboard** (`/attendant`) and **My Activity** view (`/attendant/activity`) listing their assigned areas, current sessions needing checkout or payment, and their own recorded entries, checkouts, and payments within their assigned areas only.
- **FR-31 (`VPMS-31`, Should):** The system shall automatically create deduplicated in-app notifications for registered Drivers on four lifecycle events: reservation confirmed (`reservation_confirmed`), reservation cancelled (`reservation_cancelled`), reservation expired (`reservation_expired`), and parking completed/paid (`parking_completed`). Each event shall generate at most one notice using a unique `event_key`.
- **FR-32 (`VPMS-32`, Should):** The system shall allow a Driver to view their own in-app notifications (with unread count) and mark individual notices or all of their own notices as read. A Driver shall never be able to view or mark another Driver's notifications.

### 3.9 Administrator Account, Settings, Dashboard & Reporting Controls

- **FR-33 (`VPMS-33`, Must):** The system shall allow an Administrator to create a Parking Attendant account with full name, unique email, optional phone number, temporary password, and at least one assigned active parking area.
- **FR-34 (`VPMS-34`, Must):** The system shall allow an Administrator to update an Attendant's assigned parking areas or deactivate/reactivate an Attendant account. Removing an area or deactivating an Attendant shall take effect immediately on the server, revoking active login sessions upon deactivation.
- **FR-35 (`VPMS-35`, Should):** The system shall allow an Administrator to list Driver accounts and deactivate or reactivate an eligible Driver account. The system shall block deactivating a Driver who currently has an active reservation or active/unpaid parking session, and deactivating a Driver shall immediately end their login sessions while preserving all past history.
- **FR-36 (`VPMS-36`, Should):** The system shall allow an Administrator to view and change the global reservation hold duration to any whole number of minutes between `5` and `60` (default `15`). Values outside `5–60` shall be rejected, and changes shall apply only to new reservations created afterward.
- **FR-37 (`VPMS-37`, Must):** The system shall display an Administrator Dashboard showing total slots across the system broken down by live status (`Available`, `Reserved`, `Occupied`, `Inactive`), active parking session count, and today's total collected revenue in PKR grouped strictly by the local Pakistan Standard Time (`Asia/Karachi`) calendar day.
- **FR-38 (`VPMS-38`, Should):** The system shall allow an Administrator to search and filter historical and active reservations, parking sessions, and payments by parking area, status, local date range, and search keyword (plate, ticket reference, reservation reference, or digital payment reference).
- **FR-39 (`VPMS-39`, Should):** The system shall allow an Administrator to generate on-screen parking summary reports for any chosen date range and optional area filter, clearly separating period totals (entries, completed sessions, paid count, and revenue by Cash / Simulated Digital / Zero-Fee) from the current live occupancy snapshot, and offering an optional CSV file export.
- **FR-40 (`VPMS-40`, Must):** The system shall validate every user input on the server (rejecting malformed fields, negative numbers, invalid statuses, or unknown extra fields) and execute multi-step writes inside database transactions that roll back cleanly on failure so no half-written records remain.

---

## 4. Non-Functional Requirements (NFR-01 to NFR-08)

Approved Non-Functional Requirements (`VPMS-41`–`VPMS-48`) are rewritten below with exact measurable targets. *(Note: Unapproved proposed additions `NFR-09`, `NFR-10`, and `NFR-11` are kept strictly in **Appendix A: Proposed Additions — Pending Approval**.)*

- **NFR-01 (`VPMS-41`, Should — Performance):** When up to `50` concurrent users query parking availability (`GET /api/areas` and `GET /api/areas/{id}/slots`), at least `95%` of responses shall complete within `3.0` seconds with zero server errors.
- **NFR-02 (`VPMS-42`, Must — Security & Session Handling):** The system shall hash every user password with Argon2id (never storing plain-text passwords), issue opaque random session tokens stored as SHA-256 hashes in the database, deliver sessions in `HttpOnly` and `SameSite=Lax` cookies (with the `Secure` attribute automatically enabled over HTTPS), protect every mutating API call with a CSRF token, and automatically expire any session after `30` minutes of user inactivity without letting background notification polls reset the idle timer.
- **NFR-03 (`VPMS-43`, Must — Authorization Enforcement):** Every protected API endpoint shall verify authentication, user role, resource ownership, and attendant area assignment on the server. Any unauthenticated request shall receive HTTP `401`, and any unauthorized cross-role, cross-user, or unassigned-area request shall receive HTTP `403`.
- **NFR-04 (`VPMS-44`, Should — Usability):** In a timed live user evaluation, at least `4 out of 5` first-time Drivers shall complete account registration within `3` minutes (`180` seconds), and at least `4 out of 5` Parking Attendants (after a brief 2-minute orientation) shall complete a vehicle checkout and payment within `2` minutes (`120` seconds).
- **NFR-05 (`VPMS-45`, Must — Concurrency & Transactional Reliability):** Under simultaneous competing requests for the same slot, vehicle, or session (parallel bookings, parallel entries, parallel payment retries, or booking racing with area deactivation), the system shall allow at most one winner, prevent duplicate bookings/sessions/payments, avoid deadlocks through deterministic lock ordering, and roll back completely if a database error happens before commit.
- **NFR-06 (`VPMS-46`, Must — Data Integrity):** The MySQL 8 InnoDB database shall enforce primary keys, foreign keys (`ON DELETE RESTRICT`), unique constraints (emails, normalized plates, area names, `(area_id, slot_number)`, reservation/ticket/digital payment references, `live_claims.vehicle_id`, `live_claims.slot_id`, and `notifications.event_key`), and check constraints (`hourly_rate >= 0`, `amount >= 0`, and exclusive `live_claims` reservation-vs-session check).
- **NFR-07 (`VPMS-47`, Should — Browser & Responsive Compatibility):** All main screens for Driver, Parking Attendant, and Administrator shall work cleanly without horizontal page overflow or broken layouts at both mobile width (`360 px`) and desktop width (`1280 px`) in current versions of Google Chrome and Microsoft Edge.
- **NFR-08 (`VPMS-48`, Should — Backup & Recovery):** The project shall include repeatable database backup and isolated restore scripts using `mysqldump` and `mysql` (plus clear daily Windows Task Scheduler instructions) capable of restoring the full schema and data with zero orphan foreign-key rows within `60` minutes (`3600` seconds).

---

## 5. Business Rules (BR-01 to BR-05)

- **BR-01 (Strict Role Separation):** Every person must log in with their own account and may perform only actions allowed for their role, their own records (for Drivers), or their assigned parking areas (for Attendants).
- **BR-02 (Accurate Live Inventory):** A parking slot can be reserved or occupied only if both the slot and its parking area are active and no other vehicle currently holds a live claim on it.
- **BR-03 (Electronic Gate Operations):** Every arriving vehicle—whether pre-reserved or walk-in—must be checked in electronically by an authorized Attendant so every parked car or motorcycle has a tracked session and unique ticket.
- **BR-04 (Transparent Local Billing):** Parking fees are computed strictly by the server in PKR using the entry-time hourly rate and started-hour billing, and settled via Cash, Simulated Digital (local reference), or Zero-Fee—never via external payment gateways or card data.
- **BR-05 (Reliable History & Reporting):** Completed parking events trigger clear in-app Driver notices and remain permanently intact for Attendant activity reviews, Driver history, and Administrator daily and date-range reports.

---

## 6. Domain Requirements (DR-01 to DR-06)

- **DR-01 (Vehicle Type Matching & Unique Plate):** Every vehicle and every parking slot has a fixed type (`Car` or `Motorcycle`). A Car may only use a Car slot, a Motorcycle may only use a Motorcycle slot, and each normalized registration plate may appear only once in `vehicles`.
- **DR-02 (Single Live Claim Mutual Exclusion):** At any moment, a vehicle can have at most one live claim (either one `Confirmed` reservation OR one `Active`/`Awaiting Payment` session), and a parking slot can have at most one live claim. Areas, slots, vehicles, and drivers with a live claim cannot be deactivated.
- **DR-03 (Immediate Hold Policy):** Reservations start immediately upon confirmation and expire automatically after the configured hold duration (default `15` minutes; valid range `5–60` minutes).
- **DR-04 (Ticket & State Machine Rules):** Every successful vehicle entry creates exactly one unique ticket (`TKT-xxxxx`). Slots, reservations, and parking sessions follow the strict allowed transitions shown in **Figure 12**.
- **DR-05 (Server Time & Rate Snapshot):** All timestamps and durations come exclusively from the server UTC clock (`Asia/Karachi` for display/day boundaries). The hourly rate active when a vehicle enters is copied into `parking_sessions.hourly_rate_snapshot` and never changes afterward.
- **DR-06 (Single Full Settlement):** A parking session can be paid once, in full, for the exact server-calculated PKR amount. Only after payment commits does the session become `Completed` and the slot become `Available`.

![Figure 12 — Synchronized State Diagrams](diagrams/fig12_state_diagrams.png)
*Figure 12 — Synchronized State Diagrams for Parking Slot Effective States, Reservation Lifecycle, and Parking Session Lifecycle.*

---

## 7. System Requirements (SR-01 to SR-04)

- **SR-01 (Web Application & Server Auth):** VPMS shall run in modern desktop and mobile web browsers using a React + TypeScript frontend and a FastAPI backend with server-side session storage and role checks.
- **SR-02 (Transactional Relational Storage):** VPMS shall store all operational and historical data in MySQL 8.0 InnoDB with ACID transactions, row-level locking, and separate development (`vpms_db`) and test (`vpms_test_db`) databases accessed via a least-privilege application account (`vpms_app`).
- **SR-03 (Local Non-Gateway Settlement Only):** VPMS shall record only Cash, Simulated Digital (with a unique local reference), and explicit Zero-Fee payments inside the local database, with zero integration to payment gateways or card networks.
- **SR-04 (In-App Notifications Only):** VPMS shall deliver all user notifications inside the web application's Notifications screen and unread badge, without relying on SMS, email, or external push providers.

---

## 8. Inverse Requirements (IR-01 to IR-06)

Inverse Requirements explicitly define what the system **must never do** (`VPMS-49`–`VPMS-54`):

- **IR-01 (`VPMS-49`, Must):** The system shall never allow a Driver or Parking Attendant to access Administrator pages or APIs, shall never allow a Driver to view another Driver's private vehicles, reservations, tickets, receipts, or notifications, and shall never allow an Attendant to operate on or inspect a parking area they are not assigned to.
- **IR-02 (`VPMS-50`, Must):** The system shall never allocate a parking slot that is inactive, belongs to an inactive area, mismatches the vehicle's type, is already reserved by another vehicle, or is currently occupied; and shall never allow one vehicle to hold two live reservations or sessions at the same time.
- **IR-03 (`VPMS-51`, Must):** The system shall never connect to a real payment gateway, never process real bank cards or mobile-wallet OTPs, and never accept or store credit/debit card numbers, CVV codes, or OTP fields in any form or API payload.
- **IR-04 (`VPMS-52`, Must):** The system shall never release an occupied parking slot at checkout before full payment is recorded, never alter a frozen checkout timestamp or fee on repeated checkout calls, and never accept partial or duplicate payments for the same parking session.
- **IR-05 (`VPMS-53`, Must):** Core parking workflows (searching, reserving, checking in, issuing tickets, checking out, paying, and notifying Drivers) shall never depend on physical ultrasonic/loop sensors, automated gates, ANPR cameras, GPS hardware, or external SMS/email services.
- **IR-06 (`VPMS-54`, Must):** The system shall never delete or retroactively alter completed parking sessions, tickets, rate snapshots, area/slot snapshots, or payment receipts when an area, slot, vehicle, or user is later deactivated or when area names or hourly rates are changed.

---

## 9. External Interface Requirements

### 9.1 User Interfaces (Web Screens by Role)
- **Public / Authentication:** Landing Page (`/`), Sign In & Driver Registration (`/login`), responsive navigation bar with clear role labels and accessible focus outlines.
- **Driver Screens:** Find Parking & Live Slot Grid (`/driver`), My Vehicles (`/driver/vehicles`), My Bookings & Active Tickets (`/driver/bookings`), Parking History & Printable Receipts (`/driver/history`), In-App Notifications (`/driver/notifications`), Profile & Change Password (`/profile`).
- **Parking Attendant Screens:** Dedicated **Attendant Dashboard** (`/attendant` showing personal info, assigned areas, KPIs, live sessions needing checkout/payment, and recent activity), **Attendant Profile** (`/attendant/profile` showing full name, email, phone, role, status, assigned areas, and secure password change), Entry & Checkout Console (`/attendant/operations`), Live Slot Grid (`/attendant/slots`), My Activity History (`/attendant/activity`).
- **Administrator Screens:** Admin Dashboard (`/admin`), Areas, Slots & Rates (`/admin/areas`), Accounts, Attendant Assignments & Hold Duration Setting (`/admin/accounts`), Searchable Records (`/admin/records`), Summary Reports & Optional CSV Export (`/admin/reports`), Account & Change Password (`/profile`).

### 9.2 Software & API Interfaces
- **REST API (`/api/*`):** JSON over HTTP/HTTPS with strict Pydantic v2 validation (`extra="forbid"` on payment/input schemas), `HttpOnly` session cookie (`vpms_session`), `X-CSRF-Token` header on mutating methods (`POST`, `PATCH`, `PUT`, `DELETE`), and `X-Background-Poll: 1` header on background unread-notice polling.
- **Database Interface:** Synchronous SQLAlchemy 2 over PyMySQL (`mysql+pymysql://vpms_app:...`) with Alembic schema migrations (`0001_initial_schema`).

### 9.3 Hardware & Communications Interfaces
- Runs on a standard Windows workstation/laptop with Node.js 24+, Python 3.15+, and MySQL 8.0.
- Local development uses `http://localhost:5173` proxying `/api` to `http://127.0.0.1:8000`. Optional temporary remote testing uses Cloudflare Quick Tunnel over HTTPS/HTTP2 pointing to `localhost:5173`, automatically enabling `Secure` cookies via `X-Forwarded-Proto: https` while keeping MySQL bound exclusively to `127.0.0.1:3306`.

---

## 10. Database Requirements & Synchronized ERD

The database consists of **14 MySQL 8.0 InnoDB tables** (`utf8mb4_unicode_ci`) defined identically in `backend/app/models/entities.py` and `backend/alembic/versions/0001_initial_schema.py` (documented column-by-column in `docs/ERD.md`):

1. `users` — Driver, Attendant, and Admin accounts with Argon2id `password_hash`.
2. `user_sessions` — Opaque SHA-256 hashed server sessions, CSRF token, `last_activity_at` (30-min idle timeout), `expires_at`, and `revoked_at`.
3. `attendant_areas` — Composite `(user_id, area_id)` mapping enforcing every Attendant's assigned parking areas.
4. `parking_areas` — Unique area name, location, and `is_active` flag.
5. `parking_slots` — Slots per area with unique `(area_id, slot_number)`, `vehicle_type`, and `is_active` flag.
6. `parking_rates` — Append-only versioned hourly rates per area (`CHECK hourly_rate >= 0`).
7. `vehicles` — Registered Driver vehicles (`owner_id` set) and walk-in vehicles (`owner_id NULL`) with unique `plate_normalized`.
8. `settings` — Global settings table holding `reservation_hold_minutes` (default `15`, range `5–60`).
9. `reservations` — Immediate slot holds with unique `reference` (`RES-xxxxx`), `user_id`, expiry timestamp, status enum, and immutable snapshots.
10. `parking_sessions` — Active, awaiting-payment, and completed stays with `entry_operator_id`, `exit_operator_id`, `hourly_rate_snapshot`, frozen duration/fee, and immutable snapshots.
11. `parking_tickets` — Strict 1:1 unique ticket (`TKT-xxxxx`) per `parking_sessions` row.
12. `payments` — Strict 1:0..1 single full settlement per session (`cash`, `simulated_digital`, `zero_fee`), unique `local_reference`, and `CHECK amount >= 0`.
13. `live_claims` — Dedicated mutual-exclusion lock table with `UNIQUE(vehicle_id)`, `UNIQUE(slot_id)`, and `CHECK` constraint enforcing either `reservation` or `session` (never both).
14. `notifications` — Driver in-app notices with `UNIQUE(event_key)` preventing duplicates.

**Figure 4** shows the complete synchronized Entity Relationship Diagram.

![Figure 4 — Synchronized Database Entity Relationship Diagram](diagrams/fig04_erd.png)
*Figure 4 — Synchronized Entity Relationship Diagram matching all 14 MySQL 8 InnoDB tables in `0001_initial_schema.py` and `entities.py`.*

---

## 11. Security Requirements

1. **Password Storage:** Passwords are hashed using Argon2id (`argon2-cffi`). Plain-text passwords, password hashes, and raw session tokens are never returned in any API response or displayed in the UI.
2. **Session Security:** Opaque random 32-byte tokens are hashed with SHA-256 before database storage and sent in `HttpOnly`, `SameSite=Lax` cookies (`Secure=True` automatically when `COOKIE_SECURE=true` or behind HTTPS `X-Forwarded-Proto: https`).
3. **Idle Timeout:** Sessions expire automatically after `30` minutes of inactivity (`last_activity_at`). Background polling requests send `X-Background-Poll: 1` so they do not keep idle sessions alive indefinitely.
4. **CSRF Defense:** Every mutating endpoint verifies the `X-CSRF-Token` header against the server session's CSRF token using constant-time comparison.
5. **Server-Side RBAC & Scoping:** Every route enforces role guards (`require_roles`), Driver ownership checks, and Attendant assigned-area checks (`assert_attendant_assigned_area`) directly on the server.
6. **Least-Privilege Database Access:** The application connects as `vpms_app` with privileges restricted strictly to `vpms_db` and `vpms_test_db` (never `root`).

---

## 12. System Limitations, Assumptions & Dependencies

### 12.1 Explicit System Limitations
VPMS deliberately does **not** include:
- Real online payment gateways, credit/debit card processing, mobile wallet APIs, or OTP verification.
- Physical ultrasonic/magnetic slot occupancy sensors or IoT gateways.
- Automated barrier gates or boom-arm controllers.
- Automatic Number Plate Recognition (ANPR) cameras.
- GPS navigation or live vehicle tracking.
- External SMS or email notification delivery.
- Native Android or iOS mobile apps.

### 12.2 Assumptions & Dependencies
- Users have a modern desktop or mobile web browser (Google Chrome or Microsoft Edge).
- The server workstation runs MySQL 8.0, Python 3.13–3.15, and Node.js 24+ with an accurate system clock.
- Local operational calendar days and currency default to Pakistan Standard Time (`Asia/Karachi`, UTC+05:00) and Pakistani Rupees (`PKR`), both configurable in `.env`.
- Daily backups rely on the administrator scheduling `scripts/backup_db.ps1` in Windows Task Scheduler (not auto-scheduled by the application).

---

## 13. Use Cases & Acceptance Criteria Summary

| Use Case | Primary Actor(s) | Core Acceptance Criteria (Plain English) |
|---|---|---|
| **UC-01** Authenticate | Driver, Attendant, Admin | Driver self-registers with unique email and 8+ char password; valid login opens role dashboard; invalid/inactive login fails; logout revokes session; 30-min idle expires session. |
| **UC-02** Profile & Password | Driver, Attendant, Admin | Driver edits own name/phone; Attendant views dedicated Profile (`/attendant/profile`) with assigned areas; all roles change own password only with valid current password. |
| **UC-03** Manage Vehicles | Driver, Attendant | Normalized plate uniqueness enforced; Driver edits/deactivates own unclaimed vehicle; live claim blocks edit/deactivation; walk-in never hijacks existing plate. |
| **UC-04** Areas & Slots | Admin | Create/edit unique areas and typed slots; block deactivation if live booking/session exists; block slot reactivation inside inactive area. |
| **UC-05** Hourly Rates | Admin | Save non-negative PKR rate; applies only to future entries while open/past sessions keep entry-time rate snapshot. |
| **UC-06** Availability & Search | Driver, Attendant, Admin | Overdue holds expire first; live counts match DB; Driver searches active areas by keyword and vehicle type. |
| **UC-07** Reservations | Driver, System | Atomic single winner on slot & vehicle; unique `RES-xxxxx` + countdown; owner cancels before expiry; auto-expires at `now >= expires_at`. |
| **UC-08** Vehicle Entry & Ticket | Attendant, System | Assigned-area check enforced; matches valid hold or registers walk-in; snapshots rate; issues unique `TKT-xxxxx`; zero orphan tickets on error. |
| **UC-09** Retrieve Session/Ticket | Driver, Attendant, Admin | Lookup by plate or ticket ref strictly scoped to owner (Driver) or assigned areas (Attendant). |
| **UC-10** Checkout & Payment | Attendant, System | First checkout freezes server time & started-hour PKR fee (`Awaiting Payment`, slot stays `Occupied`); exact full Cash/Simulated Digital/Zero-Fee closes session and frees slot atomically. |
| **UC-11** History, Activity & Receipts | Driver, Attendant, Admin | Printable receipt clearly labels payment mode; Driver sees own history; Attendant sees Dashboard & own assigned-area activity. |
| **UC-12** In-App Notifications | Driver, System | 4 lifecycle event notices created without duplicates; Driver reads and marks own notices read. |
| **UC-13** Accounts & Hold Setting | Admin | Create/update Attendants with 1+ active area; deactivate eligible users revoking sessions; hold duration accepts `5–60` min only. |
| **UC-14** Admin Dashboard & Records | Admin | Live slot counts + `Asia/Karachi` today's revenue; filterable bookings, sessions, and payments. |
| **UC-15** Reports & CSV | Admin | Period totals separated clearly from live occupancy snapshot; optional CSV export matches screen totals. |
| **UC-16** Validation & Integrity | System | Invalid/extra inputs rejected (`422`); failed writes roll back cleanly; DB constraints & backups protect integrity. |

---

## 14. Requirements-to-Implementation & Verification Summary

Every approved requirement (`FR-01`–`FR-40`, `NFR-01`–`NFR-08`, `IR-01`–`IR-06`, plus supporting `BR`, `DR`, `SR`) has been compared directly against the frontend source code, backend endpoints/services, MySQL schema, and executed test results. Complete per-requirement line-by-line evidence is maintained in `docs/VERIFICATION.md` and `docs/RTM.csv`.

| Category | Total | Implemented | Automated Verification Status (2026-12-25) | Honest Notes |
|---|---|---|---|---|
| **Functional (`FR-01`–`FR-40`)** | 40 | 40 Implemented | **40 Passed** (`TC-01`–`TC-40` via 44/44 pytest + Chrome E2E) | Includes dedicated Attendant Dashboard (`/attendant`) and Attendant Profile (`/attendant/profile`). |
| **Non-Functional (`NFR-01`–`NFR-08`)** | 8 | 8 Implemented | **6 Passed**, **1 Blocked** (`TC-47` Edge in sandbox; Chrome Passed), **1 Not run** (`TC-44` human usability study) | `NFR-01` load test (`200/200 ≤ 3s`), `NFR-05` concurrency (`4/4` races), `NFR-08` restore (`1.08s`) all executed and passed. |
| **Inverse (`IR-01`–`IR-06`)** | 6 | 6 Implemented | **6 Passed** (`TC-49`–`TC-54` incl. newly added driver-to-admin API test) | `TC-49` driver-to-admin API authorization gap is now closed and verified by `test_stage7_attendant_and_security.py`. |
| **Governance (`VPMS-55`, `VPMS-56`)** | 2 | Docs Ready | **2 Not run** (Pending formal team/instructor review) | Manual SRS validation & change-control sign-off cannot be fabricated. |

---

## 15. Requirements Validation, Traceability & Change Management

### 15.1 Requirements Validation (`VPMS-55`)
Before final submission, the student team and course instructor should verify:
1. Every requirement in Sections 3–8 is understandable, unambiguous, and testable.
2. Every figure (`Figure 1`–`Figure 12`) matches the running application and `docs/ERD.md`.
3. `docs/RTM.csv` maps every Jira key (`VPMS-1`–`VPMS-56`) to its Zephyr test case (`TC-01`–`TC-54`, Cycle `VPMS-R1`), code modules, database tables, and honest test status.

### 15.2 Change Management (`VPMS-56`)
- No approved requirement IDs from SRS v0.3 were silently removed, merged, or altered in meaning.
- Any new requirement or scope change (such as the illustrative `CR-01` from SRS v0.3 or the three proposed NFRs in Appendix A) must pass formal review and approval by the project team and instructor before becoming part of the approved baseline.

### 15.3 Future Improvements (Out of Current Scope)
If extended in a future release after formal approval, VPMS could add:
- Integration with real local payment gateways (such as JazzCash, EasyPaisa, or card processors) via signed webhooks.
- Optional email/SMS notifications and automated camera/barrier hardware adapters.
- Multi-campus tenant isolation and scheduled future-date advance reservations.

---

## Appendix A: Proposed Additions — Pending Approval

> **Status Notice:** The three items below (`NFR-09`, `NFR-10`, and `NFR-11`) were **not** part of the original approved SRS v0.3 baseline (`VPMS-1`–`VPMS-56`). They are documented here strictly as **Proposed Additions — Pending Approval** and must not be treated as approved baseline requirements until formally signed off under Change Request Review (`VPMS-56`).

| Proposed ID | Category | Proposed Simple-English Requirement | Status |
|---|---|---|---|
| **NFR-09** | Security / Auditability | The system should record an immutable audit log entry whenever an Administrator changes hourly rates, modifies attendant area assignments, or deactivates a user account, storing who made the change and when. | **Pending review** (Proposed Addition) |
| **NFR-10** | Accessibility | All primary web pages should meet WCAG 2.1 Level AA keyboard navigation, screen-reader landmark, form label, and color-contrast guidelines, verified by automated accessibility checks and manual keyboard testing. | **Pending review** (Proposed Addition) |
| **NFR-11** | Operational Observability | The backend should emit structured request and error logs (excluding passwords, cookies, and CSRF tokens) and expose a `/api/health` readiness endpoint confirming database connectivity and UTC clock status. | **Pending review** (Proposed Addition) |
