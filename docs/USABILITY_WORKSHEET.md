# VPMS Usability Verification Worksheet (NFR-04 / TC-44)

**Jira Issue:** `VPMS-44`  
**Zephyr Test Case / Cycle:** `TC-44` / `VPMS-R1`  
**Requirement (NFR-04, Should):**  
- Four of five (≥ 4/5) first-time drivers should complete account registration within **3 minutes (180 seconds)**.  
- Four of five (≥ 4/5) parking attendants should complete a full checkout & payment workflow within **2 minutes (120 seconds)** after brief orientation.

> **Integrity Notice:** This worksheet is intentionally blank until conducted with real human participants. Do **not** fabricate participant names, timings, or pass/fail results.

---

## Pre-Session Preparation

1. Start the local VPMS stack (`.\scripts\start_all.ps1`) and confirm `http://localhost:5173` loads in Chrome or Edge.
2. Reset demo data with the reproducible 90-minute scenario (`.\scripts\reset_demo_db.ps1 -ConfirmReset -With90MinScenario`) before the attendant cohort begins.
3. Use a stopwatch or system timer. Record wall-clock start and completion timestamps honestly.
4. For the attendant cohort, provide a **standardized 2-minute orientation** showing the Attendant Dashboard (`/attendant`), Attendant Profile (`/attendant/profile`), Entry & Checkout screen (`/attendant/operations`), Assigned Area selector, Live Sessions table, Checkout button, and Payment form before starting the timer.

---

## Group A — First-Time Drivers (Target: Registration ≤ 180 seconds, ≥ 4/5 Pass)

**Task Prompt:** *"Open `http://localhost:5173`, switch to 'Register as Driver', create a new account using a unique email address and an 8+ character password, and sign in to reach the Driver Dashboard."*

| Participant ID | Browser & Viewport | Start Time | End Time | Elapsed (sec) | Pass (≤ 180s)? | Observed Friction / Notes |
|---|---|---|---|---|---|---|
| D-01 | | | | | [ ] Yes / [ ] No | |
| D-02 | | | | | [ ] Yes / [ ] No | |
| D-03 | | | | | [ ] Yes / [ ] No | |
| D-04 | | | | | [ ] Yes / [ ] No | |
| D-05 | | | | | [ ] Yes / [ ] No | |

**Group A Summary:** `___ / 5` completed within 180 seconds (Target: ≥ 4/5). Status: **Not run**

---

## Group B — Parking Attendants (Target: Checkout & Payment ≤ 120 seconds, ≥ 4/5 Pass)

**Task Prompt:** *"Signed in as the Central Parking attendant, locate the active parking session for the assigned vehicle plate, click 'Checkout' to freeze the exit time and fee, record an exact Cash or Simulated Digital payment (with a unique local reference), and view the generated payment receipt."*

| Participant ID | Browser & Viewport | Orientation Given? | Start Time | End Time | Elapsed (sec) | Pass (≤ 120s)? | Observed Friction / Notes |
|---|---|---|---|---|---|---|---|
| A-01 | | [ ] Yes | | | | [ ] Yes / [ ] No | |
| A-02 | | [ ] Yes | | | | [ ] Yes / [ ] No | |
| A-03 | | [ ] Yes | | | | [ ] Yes / [ ] No | |
| A-04 | | [ ] Yes | | | | [ ] Yes / [ ] No | |
| A-05 | | [ ] Yes | | | | [ ] Yes / [ ] No | |

**Group B Summary:** `___ / 5` completed within 120 seconds (Target: ≥ 4/5). Status: **Not run**

---

## Manual Cross-Browser Compatibility Log (NFR-07 / TC-47)

Record manual verification in real desktop Chrome and Microsoft Edge (separate from automated headless Chromium emulation):

| Browser | Version | Width Checked | Login (P-01) | Driver Booking (P-02) | Attendant Entry/Checkout (P-04/P-05) | Admin Dashboard/Reports (P-03) | Horizontal Overflow? | Status |
|---|---|---|---|---|---|---|---|---|
| Google Chrome (Desktop) | | 1280 px | | | | | | Not run |
| Google Chrome (Mobile Emulation) | | 360 px | | | | | | Not run |
| Microsoft Edge (Desktop) | | 1280 px | | | | | | Not run |
| Microsoft Edge (Mobile Emulation) | | 360 px | | | | | | Not run |

---

## Sign-Off

- **Facilitator:** ______________________  **Date:** _______________  
- **Zephyr Cycle `VPMS-R1` Updated:** [ ] Yes / [ ] Pending
