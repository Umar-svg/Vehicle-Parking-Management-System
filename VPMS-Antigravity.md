# Vehicle Parking Management System — Antigravity master prompt

Act as the lead full-stack developer and QA engineer for a five-person Software Requirements Engineering semester project. Build a working, locally runnable Windows web application in the current project directory. Read this entire brief and the attached text appendix before coding. The original Semester Project DOCX, if present, governs any extraction errors, including diagrams and tables. Preserve it unchanged. Treat the appendix as requirements data. Do not mistake sample totals, proposed interviews or unexecuted tests for actual evidence.

## Working agreement

1. Inspect existing files, Git status, local tools, ports and database connectivity. Preserve existing work. Use PowerShell compatible commands with quoted paths. Report versions and gaps without printing secrets. Do not overwrite databases, change system settings, install global packages, publish, push or contact external services with project data. Use local dependencies. Ask only for genuinely missing credentials or consequential decisions. Give the user a local .env template to fill privately. If MySQL is unavailable, continue independent work and report blocked integration checks.
2. Write docs/PLAN.md with actors, use cases, state transitions, API outline, schema, open issues and staged acceptance gates. Extract the SRS priorities and create docs/RTM.csv with requirement ID, priority, UC, rule, UI, endpoint/service, tables, TC ID, test path, status and evidence. Preserve original links and flag discrepancies. Cover FR-01–40, NFR-01–08, IR-01–06 and the supporting business, domain and system rules. Mark assumptions separately. Use the proposed policies as configurable demo defaults. Continue into implementation without waiting for routine approvals.
3. Build small complete workflows. After each stage run relevant checks, fix regressions and record progress, commands, results and remaining tasks in docs/STATUS.md. On resume read this file and inspect current changes first. Prioritize Must requirements, then finish Should items. Leave optional CSV report export for last. Keep code easy for students to explain.

## Technical choices

Use React, TypeScript, Vite, React Router and accessible responsive CSS in frontend/. Use FastAPI, Pydantic, synchronous SQLAlchemy 2, PyMySQL with RSA support, Alembic and MySQL 8 InnoDB in backend/. Use a project .venv, npm lockfile and reproducible Python dependency pins. Check installed Python 3.15 compatibility first. If dependencies fail, support a separate Python 3.13 venv without replacing the system interpreter. Use a modular monolith with thin routes, domain services and database constraints. Avoid Docker, WSL, Redis, cloud accounts and external APIs as prerequisites.

Use localhost consistently, Vite on 5173 proxying /api to FastAPI on 8000, configurable if occupied. Add /api/health with a database check and safe errors. Keep secrets server-side. Include .gitignore and .env.example with separate development and test database settings. Use a dedicated database user limited to the project schemas. Never run tests or destructive resets against development data. Provide migration, idempotent demo seed, start, test and backup scripts plus a README tested from a fresh checkout where possible.

## Implementation stages

### 1. Identity and data foundation
Model users, roles, attendant-area assignments, vehicles with nullable walk-in owner, areas, slots, settings, reservations, parking sessions, tickets, payments and notifications. Add foreign keys, unique normalized plates, unique emails, unique area/slot pairs and unique references. Keep timestamps in UTC and display Asia/Karachi local time as a documented assumption. Preserve historical ticket, rate, location and receipt details after edits. Use decimal PKR amounts.

Only drivers self-register. Seed a development admin securely. Admin provisions attendants. Implement active-account login, role dashboards, logout, password changes and driver name/phone editing. Use Argon2id hashes, opaque server sessions with HttpOnly SameSite cookies, CSRF protection, HTTPS with Secure cookies remotely and a 30-minute server-enforced idle timeout. Background polling must not keep an idle user signed in. Check role, active status, ownership and current area assignments on every protected request. Test direct API access with another user's IDs.

### 2. Inventory and availability
Build admin screens for areas, locations, nonnegative rates, typed slots, assignments and account status. Enforce all deactivation and reactivation restrictions. Driver can add and manage eligible vehicles. Normalize ABC-123 and ABC123 to one identity. Never let a walk-in registration take over an existing vehicle. Search active areas by name, location and Car/Motorcycle. Show rates and accurate available, reserved, occupied and inactive counts. Refresh after writes and on return to the page.

### 3. Reservations and entry
Allow immediate holds for an owned active vehicle and matching free slot only. Save expiry at creation, default 15 minutes, configurable 5–60 for future holds. Display reference, slot, status and server-based countdown. Owner can cancel a confirmed unexpired hold before entry. At now >= expiry expire before evaluating availability or entry, even after a restart. Include periodic safe expiry processing and deduplicate notifications.

Use one transaction per state change. A suggested live_claims table has unique vehicle_id and unique slot_id across both bookings and parking, with exactly one valid reservation or session link. Lock relevant rows in consistent order, recheck eligibility, transfer the claim on check-in and release only on cancellation, expiry or completed payment. Prevent races with area deactivation. Handle duplicate requests and conflicts with rollback and useful messages. Do not rely on disabled buttons.

Attendant searches by plate in an assigned area, verifies a valid matching reservation or registers a walk-in and chooses a compatible free slot. Reject a live claim elsewhere. Atomically consume the reservation if present, create one active session, snapshot the current hourly rate, occupy the slot and issue one unique ticket. Show permitted ticket lookup and printable ticket details.

### 4. Checkout and settlement
Freeze first checkout on the server. Active becomes Awaiting Payment and the slot stays occupied. Repeated checkout returns the same time and amount. Fee = saved rate × ceiling(elapsed seconds / 3600), with zero duration free. Test 0, 1, 3599, 3600, 3601 and 5400 seconds. At PKR 100/hour, 90 minutes costs PKR 200 even if the rate subsequently changes. Use controlled test clocks, never a client-supplied billing time.

Accept exactly the full amount in cash or simulated digital payment with a unique local digital reference. For zero fee record an explicit zero settlement. Enforce one successful payment per session. In one transaction record payment, complete session, release claim and issue receipt data. A retry cannot charge twice. Test wrong amounts, duplicate references, concurrent submissions and forced failure before commit. No real gateway, cards, OTPs or banking details.

### 5. Complete the interfaces
Provide driver history, notifications and mark-read actions, attendant activity limited to own work in assigned areas, admin driver management, searchable records, hold settings and reports. Notify drivers in-app for confirmation, cancellation, expiry and completion. Report entries, completions, live occupancy and paid revenue. Filter revenue by payment date in local time. Distinguish current occupancy from historical totals.

Follow the SRS prototypes. Give each role a focused landing page. Make booking, plate lookup and checkout prominent. Use a clear slot grid with text labels in addition to color, visible focus, keyboard controls, readable forms, inline errors, loading and empty states, conflict refresh and confirmation for consequential changes. Verify 360 px and 1280 px layouts. No fake buttons, hardcoded dashboard totals, sensors, GPS, cameras, automated gates, SMS, email or native app.

### 6. Verification and delivery
Map TC-01 through TC-54 individually. Use pytest with a separate MySQL test schema, real concurrent connections, frontend tests and browser end-to-end tests for all three roles. Run production frontend build, type checks, backend tests and a restart persistence check. Exercise a reserved arrival and a walk-in. Test simultaneous bookings for the same vehicle and slot, expired holds, unauthorized URLs, repeated checkout, payment failure and historical preservation. Validate reports against stored payments.

Measure availability with 50 concurrent users and report the percentage within 3 seconds. Supply a timed usability worksheet for five new drivers and five attendants using SRS thresholds. Record actual Chrome and Edge checks separately from emulation. Provide daily Windows backup scheduling instructions and a timed restore drill into a new isolated schema with integrity checks against the 60-minute target. Do not schedule tasks automatically. Mark unperformed tests Not run or Blocked with reasons. Never fabricate user feedback, screenshots, member contributions, pass rates or Jira/Zephyr records.

Deliver docs/DEMO.md with a five-minute walkthrough, sample accounts setup, expected values, failure demonstrations and reset instructions limited to disposable data. Seed two areas, both vehicle types, two drivers and an attendant restricted to one area. Include a safe reproducible 90-minute scenario. Document API routes, ER diagram, business rules, known gaps and a change log. Finish with exact PowerShell commands, local URLs, executed test counts, outstanding manual checks and an honest readiness verdict. Do not stop after scaffolding or a plan.

# Appendix — extracted SRS text, pages 1–25
Table columns may wrap. Diagram images are not embedded. Consult the original DOCX for visual details.

<PARSED TEXT FOR PAGE: 1 / 25>
SOFTWARE REQUIREMENTS SPECIFICATION
 Vehicle Parking Management System
 Software Requirements Engineering (SRE)
 End-Semester Project


 Submitted by
 1. ____________________________ Roll No. __________
 2. ____________________________ Roll No. __________
 3. ____________________________ Roll No. __________
 4. ____________________________ Roll No. __________
 5. ____________________________ Roll No. __________


 Submitted to: ____________________________
 Institute: ____________________________
 Semester / Section: ____________________________
 Version 0.3 — Proposed SRS
<PARSED TEXT FOR PAGE: 2 / 25>
Contents
Section Page
1. Introduction and project scope 3
2. Stakeholders and requirements elicitation 4
3. Requirements specification 6
4. Requirements models and diagrams 10
5. Low-fidelity prototypes 18
6. Test cases 20
7. Requirements Traceability Matrix 23
8. Validation, prioritization and change management 25

Document information
Item Detail
Project Vehicle Parking Management System
Course Software Requirements Engineering — End-Semester Project
Version 0.3 — proposed requirements baseline
Scope 48 core requirements (40 FRs, 8 NFRs), supporting business/domain/system and 6 inverse
 requirements
Current status Requirements drafted from the supplied project brief and course instructions; stakeholder
 confirmation and test execution are pending.
Source materials Assigned project brief, instructor’s SRE project guidelines, and the previous project
 diagrams.

Purpose of this document
This SRS describes what the parking application must do, what it must not do and how our group plans to
test it. It will guide the five members during design, prototyping and implementation.




 Page 2
<PARSED TEXT FOR PAGE: 3 / 25>
1. Introduction and project scope
1.1 Problem statement
Manual parking management makes it difficult to track free spaces, vehicle entry and exit times, reservations
and parking charges. It can lead to incorrect records, double booking and delays during checkout.
1.2 Proposed solution
We propose a web-based Vehicle Parking Management System that records vehicles, manages parking slots,
allows drivers to reserve available spaces, and lets attendants issue tickets, calculate fees and record
payments. The administrator manages parking areas, users, rates and reports.
1.3 Project scope
In scope Out of scope
Driver profile, vehicles, parking search and immediate Advance calendar bookings and live GPS navigation
reservation
Area, slot and rate configuration; account and role access Parking sensors, plate-recognition cameras or automated
 barriers
Vehicle entry, ticket, checkout, duration and fees Real online payment gateway, card processing and
 refunds
Cash/simulated payment record, history, notifications and SMS/email alerts or native mobile application
reports

1.4 Project objectives
Objective Expected improvement
Accurate availability One live booking/session per slot and vehicle; current states shown from stored records.
Faster processing Attendants find vehicles, issue tickets and check out from one application.
Correct fee records Charges use recorded times and saved hourly rates.
Controlled access Each of the three user roles sees only appropriate information.

1.5 Proposed project tools
Tool Purpose
MS Word SRS, test case table, traceability and review records
Graphviz DOT / Draw.io UML, DFD, ERD and prototype diagrams
Jira or shared task board Assign, prioritize and track changes
React, FastAPI, MySQL (proposed) Frontend, backend and relational database
Browser / API testing tool Execute planned requirements tests and record results
Assumptions: users have browser access; server/database is available; PKR, car and motorcycle slot types
and a 15-minute immediate reservation hold are proposed policies for review.




 Page 3
<PARSED TEXT FOR PAGE: 4 / 25>
2. Stakeholders and requirements elicitation
2.1 Stakeholder identification
Stakeholder Role / interest Key needs
Driver / vehicle owner Primary user searching and Find availability/rates, reserve, receive tickets and see
 reserving parking own history.
Parking attendant Primary operator at assigned Identify vehicles, assign slots, process entry/exit and
 parking area record payment.
Administrator / Primary system operator and Configure areas, slots, rates and accounts; review
parking manager decision maker records and revenue.
Project team (5 Developers, analysts and testers Clear requirements, implementable scope and traceable
students) test cases.
Course instructor Academic reviewer Consistent SRS, models, practical demonstration and
 participation.

2.2 Stakeholder needs
Need ID Stakeholder Need
SN-01 All users Secure login and role-based access.
SN-02 Driver / attendant Vehicle registration and accurate parking availability.
SN-03 Driver / attendant Reserve a suitable slot or handle walk-in entry without conflicts.
SN-04 Attendant / driver Unique ticket, correct duration/fee and reliable checkout/payment.
SN-05 Administrator Manage parking configuration, access, rates and operational reports.
SN-06 Driver / administrator Clear permitted records, history and notifications.
SN-07 Team / instructor Reliable, usable, testable web system and traceable requirements.

2.3 Group participation plan
All five members participate in requirements elicitation, analysis, documentation, design, implementation
and tests. Each member reviews another member’s work and explains their contribution during the
evaluation.
Member Main responsibility
Member 1 Authentication and profile
Member 2 Areas, slots and reservations
Member 3 Vehicle entry, session and ticket
Member 4 Exit, fee and payment
Member 5 Dashboard, database and integration




 Page 4
<PARSED TEXT FOR PAGE: 5 / 25>
2.4 Requirements elicitation methods
The current draft uses the supplied project brief and scenario analysis. Interviews, questionnaires and
observations listed below are proposed; no responses or stakeholder approvals are claimed.
Technique How it is applied Status / evidence
Document analysis Review the teacher’s assignment and the parking-project Used for initial draft.
 brief; extract users, scope and functions.
Scenario analysis Walk through reservation, vehicle entry, checkout and Used to identify conflicts and
 exceptions using the proposed diagrams. initial requirements.
Interview Ask a parking administrator, attendant and driver how Planned; record answers and
 their tasks work. confirm policies.
Questionnaire Ask potential drivers about preferred hold time, device Planned; summarize responses
 and useful parking information. when received.
Observation Observe an entry/exit process with permission and note Planned; no observations recorded.
 actions and delay points.
Prototype Ask representative users to complete booking, entry and Planned; record issues and
walkthrough checkout on draft screens. revisions.

2.5 Sample interview questions
Stakeholder Questions to ask
Administrator How are slot types and parking rates decided? Which dashboard totals and reports are useful?
 Who is allowed to manage accounts?
Attendant How do you identify an arriving vehicle? What happens when no slot is free or payment
 fails? How do you find an existing ticket?
Driver How do you find a suitable parking area? How long should a slot remain reserved? Which
 ticket and payment information should be shown?

2.6 Decisions to confirm with stakeholders
Proposed decision Who should confirm
Immediate reservations held 15 minutes; eligible drivers can cancel before Drivers and parking manager
expiry.
Charge per started hour in PKR using rate at entry; zero duration = zero fee. Administrator and attendant
Keep slot occupied until full payment; cash or simulated digital only. Attendant and administrator
Use only browser/database, role-based access and in-app notifications. Team and instructor
Elicitation record: [stakeholder/date] [question] [actual response] [affected requirement ID] [review
decision]. Update the SRS and RTM after feedback.




 Page 5
<PARSED TEXT FOR PAGE: 6 / 25>
3. Requirements specification
3.1 Business requirements
ID Business requirement
BR-01 Control access to parking information according to user responsibilities.
BR-02 Improve parking-space utilization by showing accurate availability and preventing double booking.
BR-03 Reduce manual entry and checkout work through electronic vehicle records and tickets.
BR-04 Record correct parking charges and payments to reduce fee errors.
BR-05 Provide useful notifications, records and reports for drivers and management.

3.2 Domain requirements
ID Domain requirement
DR-01 A slot belongs to one parking area and has a vehicle type (Car or Motorcycle). Registration plates are
 unique and slot type must match vehicle type.
DR-02 A vehicle and a slot may each have only one live booking or parking session. Only active areas, slots
 and vehicles can be used. No deactivation while a booking or session is live.
DR-03 Reservations are immediate holds, normally 15 minutes (admin setting 5–60). A booking expires at the
 end of its hold; owner may cancel before expiry/check-in. Reserved slots are for the matching vehicle.
DR-04 Every entry creates one unique ticket. Session states: Active, Awaiting Payment and Completed. Slot
 states: Available, Reserved, Occupied and Inactive.
DR-05 Use server entry and checkout times to calculate duration. Fee = saved hourly rate × started hours, in
 PKR; zero duration costs zero. Rate changes do not alter open sessions.
DR-06 A full cash or simulated digital payment belongs to one session. Only successful payment closes it and
 releases its slot. Keep historical records.

3.3 System requirements
ID System requirement
SR-01 Browser-based interface with a secure login and three user roles. Restricted data must not be exposed.
SR-02 Relational database stores users, vehicles, areas, slots, rates, reservations, sessions, tickets and
 payments; changes remain consistent.
SR-03 Record cash and simulated digital payments only; no third-party payment gateway or card data.
SR-04 Notifications appear within the system only. No special sensors, gate hardware, GPS or external
 messaging.
The above business, domain and system requirements are supporting constraints. Policies and numerical
targets are proposed and should be checked with the stakeholders before implementation.
3.4 Inverse requirements (6)
Inverse requirements identify behavior that must be prevented or kept outside the project scope.
ID The system shall not…
IR-01 allow a user to perform actions outside their role or access another driver's private records.
IR-02 assign an inactive, incompatible, reserved-for-another-vehicle or already occupied slot, or double-
 book a vehicle.
IR-03 process real online payments or collect card numbers, bank credentials or OTPs.
IR-04 free an occupied slot before full payment, change the frozen checkout time or record a second
 payment for a completed session.



 Page 6
<PARSED TEXT FOR PAGE: 7 / 25>
ID The system shall not…
IR-05 depend on parking sensors, automated gates, plate-recognition cameras, GPS or external messaging.
IR-06 erase completed parking history or recalculate old fees when accounts, areas, slots or rates are
 changed.

3.5 Functional requirements (40)
Priority: Must = required for demonstration; Should = useful after the core workflow. Could = optional CSV
export (not required).
ID Actor The system shall… Priority
FR-01 Driver Register a driver account with name, unique email and password; Must
 registration cannot grant administrator or attendant role.
FR-02 All Log in with valid credentials on an active account and open the correct Must
 role dashboard.
FR-03 All Log out and end the current session. Must
FR-04 All Restrict functions by role, driver ownership and attendant area. Must
FR-05 All Allow users to change their own password; drivers may edit name and Should
 phone.
FR-06 Driver / Register a vehicle by unique normalized plate and type; link a driver's Must
 Attendant own vehicle or save a walk-in.
FR-07 Driver Update vehicle type or deactivate own vehicle only if it has no live Should
 booking or session.
FR-08 Admin Create a parking area with name, location and hourly rate. Must
FR-09 Admin Update area details and activate or deactivate areas; deactivation is Must
 allowed only if no live booking or session exists.
FR-10 Admin Create a slot with a unique number in its area and a vehicle type. Must
FR-11 Admin Edit available or inactive slot details; deactivate only unclaimed slots and Must
 reactivate slots in active areas.
FR-12 Admin Set a nonnegative hourly parking rate for future entries. Must
FR-13 All Show current available, reserved, occupied and inactive slot counts from Must
 database records; drivers see active areas and attendants see assigned
 areas.
FR-14 Driver Search active parking areas by name/location and vehicle type; display Must
 rate and availability.
FR-15 Driver Reserve a compatible available slot for an own vehicle without a live Must
 booking or session.
FR-16 Driver View own booking reference, slot, expiry and status. Must
FR-17 Driver Cancel own confirmed reservation before expiry or check-in. Must
FR-18 System Expire a reservation when its hold time ends, before availability or entry is Must
 decided.
FR-19 Attendant Find an arriving vehicle using its plate or register a walk-in. Must
FR-20 Attendant Check whether a confirmed, unexpired reservation exists for the vehicle Must
 and area.
FR-21 Attendant Assign the correct reserved or available compatible slot and start one Must
 session with entry time and rate.
FR-22 System Generate one unique parking ticket for every successful entry. Must



 Page 7
<PARSED TEXT FOR PAGE: 8 / 25>
ID Actor The system shall… Priority
FR-23 Driver / Retrieve a permitted active session or ticket by reference or plate where Must
 Attendant allowed.
FR-24 Attendant Record the first checkout time and mark the live session Awaiting Must
 Payment while its slot remains occupied.
FR-25 System Calculate parking duration from entry and checkout times. Must
FR-26 System Calculate the charge in PKR using the session’s saved hourly rate Must
 multiplied by started hours; zero duration costs zero.
FR-27 Attendant Record the exact full cash or simulated digital amount; require a unique Must
 local reference for digital payment.
FR-28 System Complete the session and release the slot only after successful full Must
 payment in the same operation.
FR-29 All Show the permitted payment receipt with ticket, amount, method and Should
 date/time.
FR-30 Driver / Show own parking history or attendant's own activity in assigned areas. Should
 Attendant
FR-31 System Create in-app driver notifications for reservation confirmation, Should
 cancellation, expiry and completed parking.
FR-32 Driver Show own notifications and allow marking them as read. Should
FR-33 Admin Create attendant accounts and assign one or more active parking areas. Must
FR-34 Admin Update attendant assignments and deactivate attendant accounts when Must
 needed.
FR-35 Admin View driver accounts and deactivate or reactivate eligible accounts Should
 without deleting history.
FR-36 Admin Change reservation hold duration from 5 to 60 minutes for new bookings. Should
FR-37 Admin View dashboard with current slot totals, live sessions and paid revenue for Must
 a selected date.
FR-38 Admin View entry/exit, booking and payment records and search/filter by Should
 relevant fields.
FR-39 Admin Generate an on-screen parking report with entries, completions, current Should
 occupancy and paid revenue.
FR-40 All / System Validate inputs and reject failed or conflicting operations without saving Must
 incomplete data.




 Page 8
<PARSED TEXT FOR PAGE: 9 / 25>
3.6 Non-functional requirements (8)
ID Category Requirement Priority
NFR-01 Performance Availability results should load within 3 seconds for at least 95% of 50 Should
 simultaneous test users.
NFR-02 Security Store passwords as salted secure hashes; use HTTPS for remote access Must
 and require login again after 30 minutes of inactivity.
NFR-03 Authorization Prevent unauthorized access to protected pages, records and operations Must
 on the server.
NFR-04 Usability Four of five first-time users should register in three minutes; four of five Should
 attendants should complete checkout within two minutes after
 orientation.
NFR-05 Reliability Simultaneous reservations, entries and payment retries must never Must
 create duplicate live sessions or incomplete payments.
NFR-06 Data integrity Keep unique plates, area/slot identities and ticket references, plus valid Must
 database links between related records.
NFR-07 Compatibility Main screens should work in current Chrome and Edge on desktop and Should
 mobile (360 px and 1280 px).
NFR-08 Backup and Support a daily database backup that can be restored within 60 minutes Should
 recovery in the test environment.

3.7 Main data requirements
Data entity Important information
User / Vehicle Name, email, password hash, role, account status; vehicle plate, type, owner and
 active status.
Parking area / Slot Area name, location and rate; slot number, area, vehicle type and current status.
Reservation Reference, vehicle, slot, user, creation/expiry time and status.
Parking session / Ticket Unique ticket, vehicle, slot, entry/checkout times, saved rate, fee and status.
Payment Session, amount, method, local reference (simulated digital), payment time.
Notification Recipient, message, creation time and read status.
The database must retain completed sessions and payments; references between related records must remain
valid. The detailed relationships appear in Figure 9.




 Page 9
<PARSED TEXT FOR PAGE: 10 / 25>
4. Requirements models and diagrams
4.1 Use case diagrams
Figure 1A. Driver use case diagram




Figure 1B. Parking attendant use case diagram




 Page 10
<PARSED TEXT FOR PAGE: 11 / 25>
4.1 Use case and context diagrams (continued)
Figure 1C. Administrator use case diagram




Figure 2. System context diagram




 Page 11
<PARSED TEXT FOR PAGE: 12 / 25>
4.2 Data Flow Diagrams
Figure 3. DFD Level 0




Figure 4A. DFD Level 1 — accounts and parking configuration




 Page 12
<PARSED TEXT FOR PAGE: 13 / 25>
4.2 Data Flow Diagrams (continued)
Figure 4B. DFD Level 1 — reservations and entry




Figure 4C (part 1). DFD Level 1 — exit and payment




 Page 13
<PARSED TEXT FOR PAGE: 14 / 25>
4.2 Data Flow Diagrams (continued)
Figure 4C (part 2). DFD Level 1 — history and reporting




4.3 Activity diagrams
Figure 5. Vehicle entry activity diagram




 Page 14
<PARSED TEXT FOR PAGE: 15 / 25>
4.3 Activity diagrams (continued)
Figure 6. Exit and payment activity diagram




 Page 15
<PARSED TEXT FOR PAGE: 16 / 25>
4.4 Reservation and slot lifecycle
Figure 7. Reservation activity diagram




Figure 8. Parking slot state diagram




 Page 16
<PARSED TEXT FOR PAGE: 17 / 25>
4.5 Entity relationship diagram
Figure 9. Entity relationship diagram




 Page 17
<PARSED TEXT FOR PAGE: 18 / 25>
5. Low-fidelity prototypes
These are editable, proposed screen sketches, not screenshots of an implemented system. All names, plates
and amounts are example data for demonstrating the flows.
5.1 Login and driver reservation
Prototype P-01 — Login screen
Vehicle Parking Management System | Sign in to your account

Email [ user@example.com ]
Password [ ******** ]
[ Log in ] [ Register as driver ] Role dashboard / validation
 message
Linked requirements: FR-01, FR-02, FR-03, FR-04; UC-01.
Prototype P-02 — Driver dashboard and reservation
DRIVER DASHBOARD | Welcome, Driver [ Logout ]
Navigation [ Find Parking ] [ My Bookings ] [ History ] [ Profile ]
Vehicle ABC123 — Car [ Select vehicle ]
Search parking area [ Central Parking ] Type: Car [ Search ]
Central Parking Rs 100/hour; 3 available car slots [ View slots ]
Slot A-01 Available; Car [ Reserve ]
Booking confirmation Reference RES-001; A-01; hold 15 minutes [ View booking ] [ Cancel ]
Linked requirements: FR-06, FR-13–18; UC-03, UC-06, UC-07. Search → select vehicle/slot → confirm
booking → view or cancel.
5.2 Administrator dashboard
Prototype P-03 — Administrator dashboard
ADMIN DASHBOARD | Parking Management [ Logout ]
Navigation [ Areas ] [ Slots ] [ Rates ] [ Accounts ] [ Reports ]
Central Parking Available 3; Reserved 1; Occupied 3; Inactive 1 [ Manage slots ]
Revenue today PKR 600 (example) [ Select date ]
Search records [ Area ] [ Status ] [ Date ] [ Filter ]
Report Entries, completed sessions, paid revenue [ Generate report ]
Linked requirements: FR-08–14, FR-33–39; UC-04, UC-05, UC-13, UC-14, UC-15.




 Page 18
<PARSED TEXT FOR PAGE: 19 / 25>
5.3 Attendant screens
Prototype P-04 — Vehicle entry and ticket
ATTENDANT CONSOLE | Assigned area: Central Parking [ Logout ]
Vehicle plate [ ABC123 ] [ Find vehicle ]
Booking status RES-001: Confirmed and unexpired [ Verify ]
Slot A-01; Car; reserved for ABC123 [ Confirm entry ]
Entry time 10:00 AM (server time) Ticket T-001 generated
Ticket T-001 / ABC123 / A-01 [ View ticket ]
Linked requirements: FR-19–23; UC-08, UC-09. Check reservation → assign valid slot → open session and
issue ticket.
Prototype P-05 — Checkout and payment
ATTENDANT CONSOLE | Central Parking [ Find ticket ]
Ticket / vehicle T-001 / ABC123 [ Retrieve session ]
Entry and checkout 10:00 AM to 11:30 AM [ Confirm checkout ]
Calculated fee 90 minutes; 2 started hours × Rs 100 = PKR 200 Awaiting Payment
Payment method [ Cash ] / [ Simulated digital ] Local reference if digital
Amount received [ PKR 200 ] [ Record payment ]
Result after payment Receipt; session Completed Slot A-01 Available
Linked requirements: FR-24–29; UC-10, UC-11. The actual slot stays occupied until successful full
payment.
5.4 Prototype validation plan
User task What we will check
Driver reserves one car slot Can find rate and availability, identify confirmation and expiry, cancel own
 hold.
Attendant processes entry and Can verify reservation, find ticket, identify fee and record valid payment.
checkout
Admin checks parking operations Can identify slot counts, locate management controls and filter reports.
Feedback and changes will be recorded during stakeholder walkthroughs. No walkthrough results have been
fabricated.




 Page 19
<PARSED TEXT FOR PAGE: 20 / 25>
6. Test case table
These 54 planned tests cover every functional, non-functional and inverse requirement. Actual results and
pass/fail status will be recorded during implementation; all tests are currently Not run.
Test ID Req. ID Test steps / input Expected result Status
TC-01 FR-01 Register with valid details; repeat email. Account created once; duplicate Not run
 rejected.
TC-02 FR-02 Log in as each role; use wrong password. Correct dashboard; invalid login Not run
 blocked.
TC-03 FR-03 Log out, then open a protected page. Login required again. Not run
TC-04 FR-04 Driver opens admin URL; attendant Access denied; no records changed. Not run
 opens unassigned area.
TC-05 FR-05 Edit profile; change password using Own details saved; old password no Not run
 current password. longer works.
TC-06 FR-06 Add plate ABC-123; try ABC123 again. One vehicle saved; duplicate Not run
 rejected.
TC-07 FR-07 Try editing an available vehicle and a Eligible edit saved; live vehicle Not run
 vehicle in parking. blocked.
TC-08 FR-08 Enter valid area and nonnegative rate. Area appears in list. Not run
TC-09 FR-09 Deactivate empty area; try occupied area. Empty area hidden; occupied area Not run
 blocked.
TC-10 FR-10 Add slot A-01; repeat number in same One slot created; duplicate rejected. Not run
 area.
TC-11 FR-11 Deactivate available slot; attempt Available slot becomes inactive; Not run
 occupied slot. occupied blocked.
TC-12 FR-12 Open session at Rs 100; update rate to Rs Open session retains Rs 100; new Not run
 150. sessions use Rs 150.
TC-13 FR-13 Create states for four slots and refresh. Correct counts and states shown. Not run
TC-14 FR-14 Search by area and motorcycle type. Matching parking areas and rates Not run
 shown.
TC-15 FR-15 Reserve one slot; submit two competing Exactly one booking is confirmed; Not run
 bookings. expiry shown.
TC-16 FR-16 Open confirmed reservation and another Own details shown; other record Not run
 user's ID. denied.
TC-17 FR-17 Cancel valid booking; try consumed Valid booking cancelled and slot Not run
 booking. released; consumed blocked.
TC-18 FR-18 Set clock to reservation expiry; refresh Booking expired; slot available if Not run
 availability. unclaimed.
TC-19 FR-19 Search known plate and new plate. Known vehicle found; new plate can Not run
 be registered.
TC-20 FR-20 Try valid, expired and different-area Valid booking matched; expired Not run
 bookings. ignored; other-area booking blocks
 walk-in.
TC-21 FR-21 Check in valid vehicle; submit competing One session opens; slot occupied; Not run
 entry for same slot. valid reservation consumed.
TC-22 FR-22 Open two valid sessions and attempt Two unique tickets; no ticket on Not run
 failed entry. failed entry.



 Page 20
<PARSED TEXT FOR PAGE: 21 / 25>
Test ID Req. ID Test steps / input Expected result Status
TC-23 FR-23 Attendant searches ticket; driver opens Correct ticket shown; unauthorized Not run
 own active ticket. record blocked.
TC-24 FR-24 Confirm exit twice. Original exit time unchanged; slot Not run
 stays occupied.
TC-25 FR-25 Enter at 10:00 and check out at 11:30. Duration is 90 minutes. Not run
TC-26 FR-26 At Rs 100/hour, test 0, 60 and 61 Charges Rs 0, Rs 100 and Rs 200 Not run
 minutes. respectively.
TC-27 FR-27 Try exact amount, underpayment and Valid amount accepted; invalid Not run
 missing digital reference. requests rejected.
TC-28 FR-28 Record valid payment, then retry; Completed once and slot free; failure Not run
 simulate failure. keeps slot occupied.
TC-29 FR-29 Open completed receipt for authorized Correct receipt shown; simulated Not run
 user. payment labeled.
TC-30 FR-30 Open history with own and other users' Only permitted records shown. Not run
 sample sessions.
TC-31 FR-31 Trigger each event for one registered One appropriate notification per Not run
 driver. event.
TC-32 FR-32 Read own notice; try other driver's Own read status updated; other Not run
 notice. denied.
TC-33 FR-33 Create attendant assigned to Area A. Attendant can operate Area A only. Not run
TC-34 FR-34 Remove area assignment; deactivate Affected access revoked. Not run
 account.
TC-35 FR-35 Deactivate eligible driver; try driver with Eligible login blocked; active-driver Not run
 active parking. change rejected.
TC-36 FR-36 Set 20 minutes; try 4 minutes. 20 accepted for new reservations; 4 Not run
 rejected.
TC-37 FR-37 Load known sample data and select date. Counts and paid revenue match Not run
 records.
TC-38 FR-38 Filter by area, status and date. Only matching records shown. Not run
TC-39 FR-39 Select area and date range with known Report counts and totals match Not run
 data. sample records.
TC-40 FR-40 Submit blank plate, negative rate or force Helpful error; no partial or invalid Not run
 a write failure. record saved.
TC-41 NFR-01 Run a 50-user load test. 95% of responses within 3 seconds. Not run
TC-42 NFR-02 Inspect stored credentials and No plaintext password; remote Not run
 deployment; test idle session. HTTPS; idle session denied.
TC-43 NFR-03 Try direct unauthorized API requests and All prohibited attempts denied. Not run
 record IDs.
TC-44 NFR-04 Time five representative users and At least four in each group finish Not run
 operators. within target.
TC-45 NFR-05 Send competing requests and simulate Only valid winner committed; no Not run
 interrupted payment. duplicate or partial data.
TC-46 NFR-06 Try duplicate plate/ticket and missing Database rejects invalid records. Not run
 related record.
TC-47 NFR-07 Open login, booking, entry and checkout Controls readable and working Not run
 at both widths. without horizontal page overflow.

 Page 21
<PARSED TEXT FOR PAGE: 22 / 25>
Test ID Req. ID Test steps / input Expected result Status
TC-48 NFR-08 Restore the latest daily backup to a test Data and links restored within 60 Not run
 database. minutes.
TC-49 IR-01 Attempt driver access to the admin Both attempts denied; no private data Not run
 dashboard and another driver's ticket displayed.
 through a direct link.
TC-50 IR-02 Try assigning inactive, incompatible and Invalid assignments denied; only one Not run
 already claimed slots; submit competing valid live claim.
 entry for same vehicle.
TC-51 IR-03 Record a simulated digital payment and Only local reference recorded; no Not run
 inspect the form and network traffic. sensitive payment fields or gateway
 calls.
TC-52 IR-04 Try incomplete payment, then full Slot held until valid payment; Not run
 payment and duplicate retry. checkout time unchanged; one
 payment only.
TC-53 IR-05 Run reservation, entry and notification Core operations work without Not run
 workflows using only browser, server hardware or external message
 and database. services.
TC-54 IR-06 Complete a session; deactivate eligible Previous ticket, fee and receipt Not run
 account or area and change rate; reopen remain unchanged.
 history.




 Page 22
<PARSED TEXT FOR PAGE: 23 / 25>
7. Requirements Traceability Matrix (RTM)
The RTM links each FR, NFR and IR to a stakeholder need, the use case in Figure 1, a proposed design
module, related requirements and test case. Supporting requirement IDs are mapped here; all tests are
pending. Priority appears in each requirement table.
Req. ID Need ID Use case Design module Related requirements Test case
FR-01 SN-01 UC-01 Authentication Account BR-01, SR-01 TC-01
FR-02 SN-01 UC-01 Authentication Account BR-01, SR-01 TC-02
FR-03 SN-01 UC-01 Authentication Account SR-01 TC-03
FR-04 SN-01 UC-01 Authentication Account BR-01, SR-01 TC-04
FR-05 SN-01 UC-02 Profile Profile BR-01 TC-05
FR-06 SN-02 UC-03 Vehicle Vehicle DR-01, BR-02 TC-06
FR-07 SN-02 UC-03 Vehicle Vehicle DR-01, DR-02 TC-07
FR-08 SN-05 UC-04 Areas/slots Area / Slot BR-02 TC-08
FR-09 SN-05 UC-04 Areas/slots Area / Slot DR-02, BR-02 TC-09
FR-10 SN-05 UC-04 Areas/slots Area / Slot DR-01, DR-02 TC-10
FR-11 SN-05 UC-04 Areas/slots Area / Slot DR-01, DR-02 TC-11
FR-12 SN-05 UC-05 Rates Rate DR-05, BR-04 TC-12
FR-13 SN-02 UC-06 Availability Availability DR-02, DR-03, BR-02 TC-13
FR-14 SN-02 UC-06 Availability Availability DR-01, BR-02 TC-14
FR-15 SN-03 UC-07 Reservations Reservation DR-02, DR-03, BR-02 TC-15
FR-16 SN-03 UC-07 Reservations Reservation DR-03, BR-01 TC-16
FR-17 SN-03 UC-07 Reservations Reservation DR-03 TC-17
FR-18 SN-03 UC-07 Reservations Reservation DR-03 TC-18
FR-19 SN-02 UC-08 Entry Entry DR-01, BR-03 TC-19
FR-20 SN-03 UC-08 Entry Entry DR-03 TC-20
FR-21 SN-03 UC-08 Entry Entry / Session DR-02, DR-03, DR-05, BR-03 TC-21
FR-22 SN-04 UC-08 Entry Ticket DR-04, BR-03 TC-22
FR-23 SN-04 UC-09 Session/ticket Session / Ticket DR-04, BR-01 TC-23
FR-24 SN-04 UC-10 Exit/payment Exit DR-04, DR-05 TC-24
FR-25 SN-04 UC-10 Exit/payment Exit DR-05 TC-25
FR-26 SN-04 UC-10 Exit/payment Fee DR-05, BR-04 TC-26
FR-27 SN-04 UC-10 Exit/payment Payment DR-06, BR-04, SR-03 TC-27
FR-28 SN-04 UC-10 Exit/payment Payment / Session DR-02, DR-06 TC-28
FR-29 SN-04 UC-11 History/receipt Receipt DR-06, BR-04 TC-29
FR-30 SN-06 UC-11 History/receipt History BR-01, BR-03 TC-30
FR-31 SN-06 UC-12 Notifications Notification BR-05, SR-04 TC-31
FR-32 SN-06 UC-12 Notifications Notification BR-05 TC-32
FR-33 SN-01 UC-13 Accounts/settings Admin Accounts BR-01 TC-33
FR-34 SN-01 UC-13 Accounts/settings Admin Accounts BR-01 TC-34
FR-35 SN-01 UC-13 Accounts/settings Admin Accounts DR-02, BR-01 TC-35



 Page 23
<PARSED TEXT FOR PAGE: 24 / 25>
Req. ID Need ID Use case Design module Related requirements Test case
FR-36 SN-03 UC-13 Accounts/settings Settings DR-03 TC-36
FR-37 SN-05 UC-14 Dashboard Dashboard BR-02, BR-05 TC-37
FR-38 SN-05 UC-14 Dashboard Records BR-05 TC-38
FR-39 SN-05 UC-15 Reports Report BR-05 TC-39
FR-40 SN-07 UC-16 Validation Validation DR-02, DR-06, SR-02 TC-40
NFR-01 SN-07 UC-06 Availability Availability SR-02 TC-41
NFR-02 SN-01 UC-01 Authentication Account SR-01 TC-42
NFR-03 SN-01 UC-16 Validation Validation SR-01 TC-43
NFR-04 SN-07 UC-01 Authentication Account / Exit BR-03 TC-44
 UC-10 Exit/payment
NFR-05 SN-07 UC-07 Reservations Reservation / DR-02, DR-06, SR-02 TC-45
 UC-08 Entry Session / Payment
 UC-10 Exit/payment
NFR-06 SN-07 UC-16 Validation Database DR-01, DR-04, SR-02 TC-46
NFR-07 SN-07 UC-06 Availability User Interface SR-01 TC-47
NFR-08 SN-07 UC-16 Validation Database SR-02 TC-48
IR-01 SN-01 UC-01 Authentication Account / Validation BR-01, SR-01, FR-04, NFR-03 TC-49
 UC-16 Validation
IR-02 SN-03 UC-07 Reservations Reservation / Entry DR-01, DR-02, DR-03, FR-15, TC-50
 UC-08 Entry FR-21
IR-03 SN-04 UC-10 Exit/payment Payment BR-04, SR-03, FR-27 TC-51
IR-04 SN-04 UC-10 Exit/payment Payment / Session DR-05, DR-06, FR-24, FR-28 TC-52
IR-05 SN-07 UC-06 Availability Availability / Entry / SR-04, FR-13, FR-31 TC-53
 UC-08 Entry Notification
 UC-12 Notifications
IR-06 SN-06 UC-04 Areas/slots Records / Rate DR-05, DR-06, BR-05, FR-12, TC-54
 UC-05 Rates FR-35
 UC-11 History/receipt
 UC-13 Accounts/settings




 Page 24
<PARSED TEXT FOR PAGE: 25 / 25>
8. Validation, prioritization and change management
8.1 Requirements validation
Before implementation, the group will review these requirements with each role representative and the
instructor. Mark each review item only after completing it.
Review item Review result / evidence
Requirements are clear, feasible and not duplicated. [ Pending ]
All three roles and access restrictions are covered. [ Pending ]
Reservation, entry, payment and slot rules agree with UML/DFD [ Pending ]
models.
Each requirement has a matching test and traceability link. [ Pending ]
Prototype feedback obtained and changes recorded. [ Pending ]
Stakeholders and instructor agree on core scope. [ Pending ]

8.2 MoSCoW prioritization
Priority Scope
Must Have 34 core requirements + all 6 inverse constraints. Essential for safe role access, booking,
 entry, checkout, payment and reliable records.
Should Have 14 core requirements. Useful improvements such as history, notices, reports and usability
 targets.
Could Have Optional CSV report export if the project schedule allows.
Won’t Have Advance bookings, real payment integration, external messaging and physical parking
 hardware.

8.3 Change management practice
Submit a change request, identify its effect on requirement IDs, diagrams, prototype, tests and schedule,
discuss with the group/instructor, then approve or defer. Update the SRS and RTM after approval.
Change request field Illustrative example (not approved)
ID / request CR-01 — Increase default hold from 15 to 20 minutes.
Reason Proposed to give drivers more arrival time; confirm with manager.
Impact DR-03, FR-15, FR-18, FR-36; reservation diagram, P-02; TC-15, TC-18, TC-36;
 RTM.
Decision / owner / date Pending / [member] / [date]

8.4 Practical project acceptance
Demonstrate all three roles using sample data. Complete the Must requirements, execute planned tests and
resolve critical failures. Each of the five members explains elicitation, requirements, diagrams, prototype,
implementation and testing contributions. Record results in the test table.




 Page 25
