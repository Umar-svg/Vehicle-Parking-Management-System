/**
 * Generates all 12 synchronized, high-resolution PNG diagrams for SRS v0.4
 * using vector SVG rendered at 2x DPI via local Google Chrome + playwright-core.
 */
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const ROOT_DIR = path.resolve(import.meta.dirname, "..");
const PLAYWRIGHT_ENTRY = path.join(ROOT_DIR, "frontend", "node_modules", "playwright-core", "index.mjs");
const { chromium } = await import(pathToFileURL(PLAYWRIGHT_ENTRY).href);

const OUT_DIR = path.join(ROOT_DIR, "docs", "diagrams");
const CHROME_PATH = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
fs.mkdirSync(OUT_DIR, { recursive: true });

const STYLE = `
  <style>
    text { font-family: 'Segoe UI', Arial, sans-serif; fill: #142e30; }
    .title { font-size: 20px; font-weight: 700; fill: #142e30; }
    .subtitle { font-size: 13px; fill: #475569; }
    .box-title { font-size: 14px; font-weight: 700; fill: #142e30; }
    .box-title-inv { font-size: 14px; font-weight: 700; fill: #ffffff; }
    .body { font-size: 12px; fill: #1e293b; }
    .small { font-size: 11px; fill: #334155; }
    .mono { font-family: Consolas, monospace; font-size: 11px; fill: #1e293b; }
    .edge { stroke: #334155; stroke-width: 1.8; fill: none; }
    .edge-dash { stroke: #475569; stroke-width: 1.6; stroke-dasharray: 6 4; fill: none; }
    .edge-accent { stroke: #006953; stroke-width: 2; fill: none; }
    .edge-danger { stroke: #b91c1c; stroke-width: 1.8; fill: none; }
    .lbl { font-size: 11px; font-weight: 600; fill: #1e293b; }
    .lbl-muted { font-size: 10.5px; fill: #475569; }
  </style>
  <defs>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#334155"/>
    </marker>
    <marker id="arrow-accent" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#006953"/>
    </marker>
    <marker id="arrow-danger" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#b91c1c"/>
    </marker>
  </defs>
`;

function wrapSvg(w, h, title, subtitle, inner) {
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}">
  ${STYLE}
  <rect x="0" y="0" width="${w}" height="${h}" fill="#ffffff"/>
  <rect x="12" y="12" width="${w - 24}" height="${h - 24}" rx="12" fill="#f9fbfb" stroke="#cbd5e1" stroke-width="1.5"/>
  <text x="32" y="44" class="title">${title}</text>
  <text x="32" y="64" class="subtitle">${subtitle}</text>
  <line x1="32" y1="76" x2="${w - 32}" y2="76" stroke="#d9e3e1" stroke-width="1.5"/>
  ${inner}
</svg>`;
}

function box(x, y, w, h, title, lines = [], fill = "#ffffff", stroke = "#006953", headerFill = null) {
  let out = `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="8" fill="${fill}" stroke="${stroke}" stroke-width="1.8"/>`;
  if (headerFill) {
    out += `<path d="M${x + 8} ${y} H${x + w - 8} Q${x + w} ${y} ${x + w} ${y + 8} V${y + 28} H${x} V${y + 8} Q${x} ${y} ${x + 8} ${y} Z" fill="${headerFill}"/>`;
    out += `<text x="${x + w / 2}" y="${y + 19}" text-anchor="middle" class="box-title-inv">${title}</text>`;
    lines.forEach((ln, idx) => {
      out += `<text x="${x + 10}" y="${y + 46 + idx * 16}" class="small">${ln}</text>`;
    });
  } else {
    const startY = lines.length === 0 ? y + h / 2 + 5 : y + 22;
    out += `<text x="${x + w / 2}" y="${startY}" text-anchor="middle" class="box-title">${title}</text>`;
    lines.forEach((ln, idx) => {
      out += `<text x="${x + w / 2}" y="${y + 40 + idx * 16}" text-anchor="middle" class="small">${ln}</text>`;
    });
  }
  return out;
}

function diamond(cx, cy, rx, ry, label1, label2 = "") {
  const pts = `${cx},${cy - ry} ${cx + rx},${cy} ${cx},${cy + ry} ${cx - rx},${cy}`;
  let out = `<polygon points="${pts}" fill="#fef3c7" stroke="#b45309" stroke-width="1.8"/>`;
  if (label2) {
    out += `<text x="${cx}" y="${cy - 3}" text-anchor="middle" class="lbl">${label1}</text>`;
    out += `<text x="${cx}" y="${cy + 12}" text-anchor="middle" class="lbl">${label2}</text>`;
  } else {
    out += `<text x="${cx}" y="${cy + 4}" text-anchor="middle" class="lbl">${label1}</text>`;
  }
  return out;
}

function pill(x, y, w, h, label, fill = "#e2f3eb", stroke = "#006953") {
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${h / 2}" fill="${fill}" stroke="${stroke}" stroke-width="1.8"/>
  <text x="${x + w / 2}" y="${y + h / 2 + 4}" text-anchor="middle" class="lbl">${label}</text>`;
}

const DIAGRAMS = [
  // FIGURE 1: System Context Diagram
  {
    file: "fig01_system_context.png",
    w: 1040,
    h: 520,
    svg: wrapSvg(
      1040,
      520,
      "Figure 1 — VPMS System Context Diagram",
      "Three authorized human actors interact with the web system; no physical sensors, gates, GPS, SMS, or external payment gateways exist.",
      `
      <!-- Central System -->
      <ellipse cx="520" cy="275" rx="165" ry="95" fill="#e2f3eb" stroke="#006953" stroke-width="2.5"/>
      <text x="520" y="260" text-anchor="middle" class="title">Vehicle Parking</text>
      <text x="520" y="284" text-anchor="middle" class="title">Management System</text>
      <text x="520" y="308" text-anchor="middle" class="small">(React + FastAPI + MySQL 8)</text>

      <!-- Actors -->
      ${box(50, 120, 210, 86, "Driver", ["Self-registers, manages vehicles,", "searches areas & books slots"], "#ffffff", "#006953", "#006953")}
      ${box(50, 345, 210, 92, "Parking Attendant", ["Assigned-area dashboard, profile,", "entry/exit, fees & payments"], "#ffffff", "#1d4ed8", "#1d4ed8")}
      ${box(780, 225, 215, 100, "Administrator", ["Configures areas, slots, rates,", "attendants, drivers, hold policy,", "records & reports"], "#ffffff", "#142e30", "#142e30")}

      <!-- Flows -->
      <path d="M260 150 Q355 148 398 210" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="395" y="138" text-anchor="middle" class="lbl">Register, login, vehicles, search, reserve/cancel</text>
      <path d="M366 242 Q315 224 260 190" class="edge" marker-end="url(#arrow)"/>
      <text x="242" y="246" text-anchor="middle" class="lbl-muted">Live availability, tickets, receipts, notices</text>

      <path d="M260 368 Q332 356 376 326" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="336" y="318" text-anchor="middle" class="lbl">Plate lookup, walk-in, entry, checkout, pay</text>
      <path d="M402 348 Q345 408 260 415" class="edge" marker-end="url(#arrow)"/>
      <text x="415" y="424" text-anchor="middle" class="lbl-muted">Assigned areas, tickets, frozen fees, receipts, activity</text>

      <path d="M780 250 L685 258" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="735" y="210" text-anchor="middle" class="lbl">Areas, slots, rates, accounts, settings</text>
      <path d="M685 292 L780 298" class="edge" marker-end="url(#arrow)"/>
      <text x="735" y="352" text-anchor="middle" class="lbl-muted">Dashboard totals, records, reports, CSV</text>

      <!-- Out of Scope Box -->
      <rect x="305" y="445" width="430" height="44" rx="8" fill="#fef2f2" stroke="#fca5a5" stroke-width="1.5"/>
      <text x="520" y="464" text-anchor="middle" class="lbl" fill="#991b1b">Explicitly Out of Scope (IR-03, IR-05):</text>
      <text x="520" y="480" text-anchor="middle" class="small">Real payment gateways/cards/OTPs · Sensors · Gates · ANPR Cameras · GPS · SMS/Email</text>
      `
    ),
  },

  // FIGURE 2: Use Case Diagram
  {
    file: "fig02_use_cases.png",
    w: 1120,
    h: 720,
    svg: wrapSvg(
      1120,
      720,
      "Figure 2 — Synchronized Use Case Diagram (UC-01 through UC-16)",
      "Shows exact role permissions for Driver, Parking Attendant (with dedicated Dashboard & Profile), and Administrator.",
      `
      <!-- System Boundary -->
      <rect x="235" y="96" width="650" height="594" rx="12" fill="#ffffff" stroke="#142e30" stroke-width="2"/>
      <text x="560" y="120" text-anchor="middle" class="box-title">Vehicle Parking Management System (VPMS)</text>

      <!-- Actors -->
      ${box(32, 165, 165, 64, "Driver", ["Self-registered", "vehicle owner"], "#e2f3eb", "#006953")}
      ${box(32, 425, 165, 74, "Parking Attendant", ["Assigned-area", "operations staff"], "#dbeafe", "#1d4ed8")}
      ${box(922, 310, 165, 74, "Administrator", ["System & parking", "configuration"], "#f1f5f9", "#142e30")}

      <!-- Use Case Ovals Column 1 -->
      ${pill(265, 136, 250, 34, "UC-01 Authenticate (Login / Logout)")}
      ${pill(265, 180, 250, 34, "UC-02 Profile & Change Password")}
      ${pill(265, 224, 250, 34, "UC-03 Register / Manage Vehicles")}
      ${pill(265, 268, 250, 34, "UC-06 Find Parking / Live Availability")}
      ${pill(265, 312, 250, 34, "UC-07 Reserve / Cancel Hold")}
      ${pill(265, 356, 250, 34, "UC-09 Retrieve Ticket / Session")}
      ${pill(265, 400, 250, 34, "UC-11 History, Activity & Receipts")}
      ${pill(265, 444, 250, 34, "UC-12 Read In-App Notifications")}
      ${pill(265, 496, 250, 34, "UC-08 Vehicle Entry & Walk-in", "#dbeafe", "#1d4ed8")}
      ${pill(265, 540, 250, 34, "UC-10 Checkout, Fee & Payment", "#dbeafe", "#1d4ed8")}
      ${pill(265, 584, 250, 34, "Attendant Dashboard & Profile", "#dbeafe", "#1d4ed8")}

      <!-- Use Case Ovals Column 2 -->
      ${pill(600, 180, 260, 34, "UC-04 Manage Areas & Slots", "#f1f5f9", "#142e30")}
      ${pill(600, 232, 260, 34, "UC-05 Configure Hourly Rates", "#f1f5f9", "#142e30")}
      ${pill(600, 284, 260, 34, "UC-13 Manage Accounts & Hold Setting", "#f1f5f9", "#142e30")}
      ${pill(600, 336, 260, 34, "UC-14 Admin Dashboard & Records", "#f1f5f9", "#142e30")}
      ${pill(600, 388, 260, 34, "UC-15 Reports & Optional CSV", "#f1f5f9", "#142e30")}
      ${pill(595, 520, 265, 42, "UC-16 Validate, Authorize & Lock", "#fef3c7", "#b45309")}

      <!-- Driver Links -->
      <line x1="197" y1="185" x2="265" y2="153" class="edge"/>
      <line x1="197" y1="190" x2="265" y2="197" class="edge"/>
      <line x1="197" y1="195" x2="265" y2="241" class="edge"/>
      <line x1="197" y1="200" x2="265" y2="285" class="edge"/>
      <line x1="197" y1="205" x2="265" y2="329" class="edge"/>
      <line x1="197" y1="210" x2="265" y2="373" class="edge"/>
      <line x1="197" y1="215" x2="265" y2="417" class="edge"/>
      <line x1="197" y1="220" x2="265" y2="461" class="edge"/>

      <!-- Attendant Links -->
      <line x1="197" y1="435" x2="265" y2="158" class="edge-dash"/>
      <line x1="197" y1="442" x2="265" y2="202" class="edge-dash"/>
      <line x1="197" y1="450" x2="265" y2="290" class="edge-dash"/>
      <line x1="197" y1="458" x2="265" y2="378" class="edge-dash"/>
      <line x1="197" y1="464" x2="265" y2="420" class="edge-dash"/>
      <line x1="197" y1="472" x2="265" y2="513" class="edge-accent"/>
      <line x1="197" y1="480" x2="265" y2="557" class="edge-accent"/>
      <line x1="197" y1="488" x2="265" y2="601" class="edge-accent"/>

      <!-- Admin Links -->
      <path d="M922 320 C900 150 850 142 515 150" class="edge-dash"/>
      <line x1="922" y1="328" x2="860" y2="197" class="edge"/>
      <line x1="922" y1="335" x2="860" y2="249" class="edge"/>
      <line x1="922" y1="342" x2="860" y2="301" class="edge"/>
      <line x1="922" y1="350" x2="860" y2="353" class="edge"/>
      <line x1="922" y1="358" x2="860" y2="405" class="edge"/>

      <!-- Include arrows to UC-16 -->
      <path d="M515 329 L595 530" class="edge-dash" marker-end="url(#arrow)"/>
      <path d="M515 513 L595 538" class="edge-dash" marker-end="url(#arrow)"/>
      <path d="M515 557 L595 545" class="edge-dash" marker-end="url(#arrow)"/>
      <path d="M730 422 L730 520" class="edge-dash" marker-end="url(#arrow)"/>
      <text x="536" y="468" text-anchor="end" class="lbl-muted">&lt;&lt;include&gt;&gt;</text>
      <text x="742" y="476" class="lbl-muted">&lt;&lt;include&gt;&gt;</text>
      `
    ),
  },

  // FIGURE 3: System Architecture Diagram
  {
    file: "fig03_architecture.png",
    w: 1080,
    h: 560,
    svg: wrapSvg(
      1080,
      560,
      "Figure 3 — VPMS Modular Monolith System Architecture",
      "Matches actual runtime topology: Browser -> Vite Proxy (localhost:5173) -> FastAPI (127.0.0.1:8000) -> MySQL 8 InnoDB (127.0.0.1:3306).",
      `
      <!-- Client Tier -->
      ${box(40, 120, 235, 190, "Client Browser", ["Chrome / Edge (Desktop 1280px", "& Mobile 360px)", "", "React 19 + TypeScript SPA", "React Router 7 + Accessible CSS", "HttpOnly Cookie + X-CSRF-Token", "X-Background-Poll: 1 (notices)"], "#e2f3eb", "#006953", "#006953")}

      <!-- Optional Remote Tunnel -->
      ${box(40, 350, 235, 115, "Optional Remote Access", ["Cloudflare Quick Tunnel (HTTPS)", "HTTP/2 -> localhost:5173", "Sets X-Forwarded-Proto: https", "Auto-enables Secure cookies"], "#fef3c7", "#b45309", "#b45309")}

      <!-- Vite Proxy Tier -->
      ${box(325, 120, 210, 190, "Frontend Server (Vite 6)", ["localhost:5173", "allowedHosts whitelist", "Static SPA / Dev Server", "", "Same-Origin Proxy:", "/api/* -> 127.0.0.1:8000", "xfwd: true (preserves HTTPS)"], "#ffffff", "#1d4ed8", "#1d4ed8")}

      <!-- Backend Tier -->
      ${box(585, 105, 240, 360, "FastAPI Backend (127.0.0.1:8000)", [
        "Thin REST Routes (/api/*)",
        "──────────────────────",
        "Security & Auth Dependencies:",
        "• Argon2id password hashes",
        "• Opaque server sessions",
        "• 30-min idle timeout",
        "• CSRF & RBAC / Area guards",
        "──────────────────────",
        "Domain Services:",
        "• auth_service & inventory_service",
        "• reservation_service & expiry",
        "• entry_service & checkout_service",
        "• reporting_service (Asia/Karachi)",
        "──────────────────────",
        "Startup + 30s Expiry Sweep Worker",
        "Synchronous SQLAlchemy 2 + Alembic"
      ], "#ffffff", "#142e30", "#142e30")}

      <!-- Database Tier -->
      ${box(875, 130, 170, 225, "MySQL 8.0 InnoDB", [
        "127.0.0.1:3306",
        "(NEVER public)",
        "",
        "User: vpms_app",
        "(least-privilege)",
        "",
        "• vpms_db (Dev/Demo)",
        "• vpms_test_db (Tests)",
        "14 InnoDB tables",
        "FK + UQ + CHECK locks"
      ], "#f1f5f9", "#006953", "#006953")}

      <!-- Backup Box -->
      ${box(875, 385, 170, 80, "Backups (NFR-08)", ["mysqldump scripts", "Daily Task Scheduler", "Isolated restore drill"], "#ffffff", "#475569", "#475569")}

      <!-- Arrows -->
      <path d="M275 215 L325 215" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <path d="M275 405 Q310 405 325 280" class="edge-dash" marker-end="url(#arrow)"/>
      <path d="M535 215 L585 215" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <path d="M825 235 L875 235" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <path d="M960 355 L960 385" class="edge-dash" marker-end="url(#arrow)"/>
      `
    ),
  },

  // FIGURE 4: Complete Accurate 14-Table ERD
  {
    file: "fig04_erd.png",
    w: 1320,
    h: 880,
    svg: wrapSvg(
      1320,
      880,
      "Figure 4 — Synchronized Database Entity Relationship Diagram (All 14 MySQL 8 InnoDB Tables)",
      "Exact match with backend/alembic/versions/0001_initial_schema.py and backend/app/models/entities.py (all PKs, FKs, UQs, CHECKs).",
      `
      <!-- Row 1: Identity & Config -->
      ${box(32, 102, 235, 162, "users", ["PK user_id BIGINT", "UQ email VARCHAR(255)", "name, phone", "password_hash (Argon2id)", "role ENUM(driver,attendant,admin)", "is_active BOOL", "created_at, updated_at"], "#ffffff", "#142e30", "#142e30")}
      ${box(305, 102, 240, 150, "user_sessions", ["PK session_token_hash CHAR(64)", "FK user_id -> users", "csrf_token CHAR(64)", "created_at, last_activity_at", "expires_at, revoked_at", "IX (user_id, revoked_at)"], "#ffffff", "#475569", "#475569")}
      ${box(585, 102, 225, 130, "attendant_areas", ["PK/FK user_id -> users", "PK/FK area_id -> parking_areas", "assigned_at DATETIME(6)", "Enforces attendant area scope"], "#dbeafe", "#1d4ed8", "#1d4ed8")}
      ${box(850, 102, 215, 138, "parking_areas", ["PK area_id BIGINT", "UQ name VARCHAR(120)", "location VARCHAR(255)", "is_active BOOL", "created_at, updated_at"], "#e2f3eb", "#006953", "#006953")}
      ${box(1095, 102, 193, 130, "settings", ["PK setting_key VARCHAR(64)", "setting_value VARCHAR(255)", "updated_at DATETIME(6)", "FK updated_by -> users"], "#f8fafc", "#475569", "#475569")}

      <!-- Row 2: Vehicles, Slots, Rates, Notifications -->
      ${box(32, 310, 235, 152, "vehicles", ["PK vehicle_id BIGINT", "FK owner_id -> users (NULL walk-in)", "plate_display VARCHAR(32)", "UQ plate_normalized VARCHAR(32)", "vehicle_type ENUM(car,moto)", "is_active BOOL"], "#ffffff", "#006953", "#006953")}
      ${box(305, 310, 240, 152, "notifications", ["PK notice_id BIGINT", "FK user_id -> users", "UQ event_key VARCHAR(120)", "event_type ENUM(4 events)", "message VARCHAR(500)", "is_read BOOL, created_at, read_at"], "#ffffff", "#1d4ed8", "#1d4ed8")}
      ${box(850, 285, 215, 152, "parking_slots", ["PK slot_id BIGINT", "FK area_id -> parking_areas", "UQ(area_id, slot_number)", "vehicle_type ENUM(car,moto)", "is_active BOOL", "created_at, updated_at"], "#e2f3eb", "#006953", "#006953")}
      ${box(1095, 285, 193, 135, "parking_rates", ["PK rate_id BIGINT", "FK area_id -> parking_areas", "hourly_rate DECIMAL(10,2)", "CK hourly_rate >= 0", "effective_at, FK created_by"], "#ffffff", "#006953", "#006953")}

      <!-- Center: LIVE_CLAIMS (Mutual Exclusion) -->
      ${box(580, 285, 235, 185, "live_claims (Mutex)", ["PK claim_id BIGINT", "UQ/FK vehicle_id -> vehicles", "UQ/FK slot_id -> parking_slots", "FK area_id -> parking_areas", "claim_type ENUM(res,session)", "UQ/FK reservation_id (NULL)", "UQ/FK session_id (NULL)", "CK exact XOR res vs session"], "#fef3c7", "#b45309", "#b45309")}

      <!-- Row 3: Reservations, Sessions, Tickets, Payments -->
      ${box(32, 520, 290, 215, "reservations", ["PK reservation_id BIGINT", "UQ reference VARCHAR(32)", "FK user_id -> users", "FK vehicle_id -> vehicles", "FK slot_id -> parking_slots", "FK area_id -> parking_areas", "confirmed_at, expires_at, closed_at", "status ENUM(confirmed,cancelled,", "  expired,consumed)", "Snapshots: area, loc, slot, plate, type"], "#ffffff", "#b45309", "#b45309")}
      ${box(365, 510, 355, 260, "parking_sessions", ["PK session_id BIGINT", "FK vehicle_id -> vehicles", "FK slot_id -> parking_slots", "FK area_id -> parking_areas", "FK rate_id -> parking_rates", "UQ/FK reservation_id (nullable)", "FK entry_operator_id, exit_operator_id", "entry_time, checkout_time, completed_at", "hourly_rate_snapshot DECIMAL(10,2)", "duration_seconds, billed_hours, fee_amount", "status ENUM(active,awaiting_payment,completed)", "Snapshots: area, loc, slot, plate, type"], "#ffffff", "#142e30", "#142e30")}
      ${box(765, 520, 230, 128, "parking_tickets", ["PK ticket_id BIGINT", "UQ/FK session_id -> sessions", "UQ reference VARCHAR(32)", "issued_at DATETIME(6)", "(Strict 1:1 with session)"], "#e2f3eb", "#006953", "#006953")}
      ${box(1025, 520, 262, 165, "payments", ["PK payment_id BIGINT", "UQ/FK session_id -> sessions", "FK recorded_by -> users", "amount DECIMAL(10,2) CK >= 0", "method ENUM(cash,simulated_digital,", "  zero_fee)", "UQ local_reference (nullable)", "paid_at DATETIME(6)"], "#dbeafe", "#1d4ed8", "#1d4ed8")}

      <!-- Key Relationships -->
      <line x1="267" y1="160" x2="305" y2="160" class="edge" marker-end="url(#arrow)"/>
      <text x="286" y="152" text-anchor="middle" class="lbl-muted">1:0..*</text>

      <line x1="150" y1="264" x2="150" y2="310" class="edge" marker-end="url(#arrow)"/>
      <text x="176" y="292" class="lbl-muted">0..1:0..*</text>

      <line x1="267" y1="230" x2="340" y2="310" class="edge" marker-end="url(#arrow)"/>
      <line x1="810" y1="165" x2="850" y2="165" class="edge" marker-end="url(#arrow)"/>
      <line x1="955" y1="240" x2="955" y2="285" class="edge" marker-end="url(#arrow)"/>
      <line x1="1065" y1="210" x2="1140" y2="285" class="edge" marker-end="url(#arrow)"/>

      <!-- live_claims links (routed cleanly without crossing box text) -->
      <path d="M267 435 L286 435 L286 484 L562 484 L562 410 L580 410" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <path d="M850 360 L815 360" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <path d="M625 470 L625 494 L190 494 L190 520" class="edge-dash" marker-end="url(#arrow)"/>
      <path d="M695 470 L695 510" class="edge-dash" marker-end="url(#arrow)"/>

      <!-- reservation -> session (0..1:0..1) -->
      <line x1="322" y1="620" x2="365" y2="620" class="edge" marker-end="url(#arrow)"/>
      <text x="343" y="610" text-anchor="middle" class="lbl-muted">0..1</text>

      <!-- session -> ticket (1:1) and payment (1:0..1) -->
      <line x1="720" y1="585" x2="765" y2="585" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="742" y="576" text-anchor="middle" class="lbl-muted">1:1</text>

      <path d="M720 680 L1025 630" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="885" y="672" text-anchor="middle" class="lbl-muted">1 : 0..1 (single full payment)</text>

      <!-- Integrity Legend -->
      <rect x="32" y="790" width="1256" height="58" rx="8" fill="#f1f5f9" stroke="#cbd5e1"/>
      <text x="52" y="814" class="lbl">Database Integrity Guarantees (NFR-06, DR-01–DR-06, IR-06):</text>
      <text x="52" y="834" class="small">All 14 tables use InnoDB + utf8mb4_unicode_ci + ON DELETE RESTRICT foreign keys. Unique constraints prevent duplicate emails, plates, area names, slot numbers, ticket refs, digital refs, and double live claims.</text>
      `
    ),
  },

  // FIGURE 5: Data Flow Diagram (Level 1 Overview)
  {
    file: "fig05_dfd.png",
    w: 1120,
    h: 640,
    svg: wrapSvg(
      1120,
      640,
      "Figure 5 — VPMS Data Flow Diagram (Level 1 Synchronized Overview)",
      "Maps the six core functional processes to the actual relational data stores (D1–D6).",
      `
      <!-- External Entities -->
      ${box(32, 130, 150, 62, "Driver", [], "#e2f3eb", "#006953")}
      ${box(32, 305, 150, 68, "Parking Attendant", [], "#dbeafe", "#1d4ed8")}
      ${box(32, 485, 150, 62, "Administrator", [], "#f1f5f9", "#142e30")}

      <!-- Processes -->
      ${pill(260, 110, 250, 56, "1.0 Auth, Sessions & Profile", "#ffffff", "#142e30")}
      ${pill(260, 195, 250, 56, "2.0 Areas, Slots, Rates & Settings", "#ffffff", "#142e30")}
      ${pill(260, 280, 250, 56, "3.0 Availability, Holds & Expiry", "#ffffff", "#006953")}
      ${pill(260, 365, 250, 56, "4.0 Vehicle Entry & Ticketing", "#ffffff", "#1d4ed8")}
      ${pill(260, 450, 250, 56, "5.0 Checkout, Fee & Payment", "#ffffff", "#1d4ed8")}
      ${pill(260, 535, 250, 56, "6.0 History, Notices & Reports", "#ffffff", "#006953")}

      <!-- Data Stores -->
      ${box(735, 110, 345, 58, "D1: users, user_sessions, attendant_areas", [], "#f8fafc", "#334155")}
      ${box(735, 192, 345, 58, "D2: vehicles", [], "#f8fafc", "#334155")}
      ${box(735, 274, 345, 58, "D3: areas, slots, rates & settings", ["parking_areas, parking_slots, parking_rates, settings"], "#f8fafc", "#334155")}
      ${box(735, 356, 345, 58, "D4: reservations, live_claims", [], "#fef3c7", "#b45309")}
      ${box(735, 438, 345, 58, "D5: parking_sessions, parking_tickets", [], "#f8fafc", "#334155")}
      ${box(735, 520, 345, 58, "D6: payments, notifications", [], "#f8fafc", "#334155")}

      <!-- Entity to Process arrows -->
      <line x1="182" y1="150" x2="260" y2="138" class="edge" marker-end="url(#arrow)"/>
      <line x1="182" y1="168" x2="260" y2="305" class="edge" marker-end="url(#arrow)"/>
      <line x1="182" y1="182" x2="260" y2="555" class="edge-dash" marker-end="url(#arrow)"/>

      <line x1="182" y1="322" x2="260" y2="312" class="edge" marker-end="url(#arrow)"/>
      <line x1="182" y1="340" x2="260" y2="392" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <line x1="182" y1="355" x2="260" y2="475" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <line x1="182" y1="365" x2="260" y2="562" class="edge-dash" marker-end="url(#arrow)"/>

      <line x1="182" y1="505" x2="260" y2="225" class="edge" marker-end="url(#arrow)"/>
      <line x1="182" y1="525" x2="260" y2="572" class="edge" marker-end="url(#arrow)"/>

      <!-- Process to Data Store arrows -->
      <line x1="510" y1="138" x2="735" y2="138" class="edge" marker-end="url(#arrow)"/>
      <text x="622" y="128" text-anchor="middle" class="lbl-muted">Argon2id login, CSRF, profile</text>

      <line x1="510" y1="300" x2="735" y2="220" class="edge-dash" marker-end="url(#arrow)"/>
      <line x1="510" y1="223" x2="735" y2="300" class="edge" marker-end="url(#arrow)"/>
      <rect x="546" y="250" width="154" height="16" rx="4" fill="#fafbfc"/>
      <text x="623" y="262" text-anchor="middle" class="lbl-muted">Areas, slots, versioned rates</text>

      <line x1="510" y1="308" x2="735" y2="380" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <rect x="546" y="334" width="154" height="16" rx="4" fill="#fafbfc"/>
      <text x="623" y="346" text-anchor="middle" class="lbl-muted">Expire holds, lock live_claims</text>

      <line x1="510" y1="393" x2="735" y2="462" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <rect x="536" y="418" width="174" height="16" rx="4" fill="#fafbfc"/>
      <text x="623" y="430" text-anchor="middle" class="lbl-muted">Transfer claim, snapshot rate, ticket</text>

      <line x1="510" y1="478" x2="735" y2="545" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <rect x="538" y="502" width="170" height="16" rx="4" fill="#fafbfc"/>
      <text x="623" y="514" text-anchor="middle" class="lbl-muted">Freeze exit, payment, release claim</text>

      <line x1="510" y1="563" x2="735" y2="563" class="edge" marker-end="url(#arrow)"/>
      <text x="622" y="582" text-anchor="middle" class="lbl-muted">Scoped history, notices, PKT reports</text>
      `
    ),
  },

  // FIGURE 6: Driver Activity Diagram
  {
    file: "fig06_driver_activity.png",
    w: 980,
    h: 640,
    svg: wrapSvg(
      980,
      640,
      "Figure 6 — Driver Activity Diagram",
      "End-to-end driver workflow from self-registration and vehicle management to reservation, tickets, history, and notices.",
      `
      <circle cx="490" cy="108" r="11" fill="#142e30"/>
      <line x1="490" y1="119" x2="490" y2="146" class="edge" marker-end="url(#arrow)"/>
      ${pill(335, 146, 310, 40, "Register Driver Account (or Log In)")}
      <line x1="490" y1="186" x2="490" y2="216" class="edge" marker-end="url(#arrow)"/>
      ${pill(310, 216, 360, 40, "Manage Own Profile, Password & Vehicles (/driver/vehicles)")}
      <line x1="490" y1="256" x2="490" y2="286" class="edge" marker-end="url(#arrow)"/>
      ${pill(290, 286, 400, 40, "Search Active Areas by Name/Location & Vehicle Type (/driver)")}
      <line x1="490" y1="326" x2="490" y2="356" class="edge" marker-end="url(#arrow)"/>
      ${diamond(490, 392, 130, 36, "Compatible slot", "available?")}

      <!-- No branch -->
      <path d="M620 392 L790 392 L790 306 L690 306" class="edge-danger" marker-end="url(#arrow-danger)"/>
      <text x="705" y="382" text-anchor="middle" class="lbl">No (adjust search)</text>

      <!-- Yes branch -->
      <line x1="490" y1="428" x2="490" y2="458" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="515" y="448" class="lbl">Yes</text>
      ${pill(285, 458, 410, 42, "Reserve Slot -> Receive RES-xxxxx & Live Server Countdown", "#e2f3eb", "#006953")}
      <line x1="490" y1="500" x2="490" y2="528" class="edge" marker-end="url(#arrow)"/>

      <!-- 3 Outcomes -->
      ${box(50, 528, 250, 74, "Cancel Hold Before Expiry", ["Status -> Cancelled; slot freed;", "cancellation notice created"], "#fef2f2", "#b91c1c")}
      ${box(365, 528, 250, 74, "Arrive & Check In via Attendant", ["Ticket issued -> Checkout & Pay;", "view History, Receipt & Notice"], "#e2f3eb", "#006953")}
      ${box(680, 528, 250, 74, "No Arrival Before Expiry", ["Auto-expired at now >= expires_at;", "slot freed; expiry notice created"], "#fef3c7", "#b45309")}

      <path d="M380 500 L175 528" class="edge" marker-end="url(#arrow)"/>
      <path d="M600 500 L805 528" class="edge" marker-end="url(#arrow)"/>
      `
    ),
  },

  // FIGURE 7: Parking Attendant Activity Diagram
  {
    file: "fig07_attendant_activity.png",
    w: 1060,
    h: 680,
    svg: wrapSvg(
      1060,
      680,
      "Figure 7 — Parking Attendant Activity Diagram (Including Dashboard & Profile)",
      "Reflects the complete Parking Attendant module: Dashboard (/attendant), Profile (/attendant/profile), Operations, Slots & Activity.",
      `
      <circle cx="530" cy="106" r="11" fill="#1d4ed8"/>
      <line x1="530" y1="117" x2="530" y2="142" class="edge" marker-end="url(#arrow)"/>
      ${pill(345, 142, 370, 38, "Log In as Active Attendant -> Open Dashboard (/attendant)", "#dbeafe", "#1d4ed8")}

      <!-- Branch Bar -->
      <line x1="165" y1="205" x2="895" y2="205" stroke="#142e30" stroke-width="3"/>
      <line x1="530" y1="180" x2="530" y2="205" class="edge"/>

      <!-- Lane 1: Profile -->
      <line x1="165" y1="205" x2="165" y2="235" class="edge" marker-end="url(#arrow)"/>
      ${box(35, 235, 265, 124, "Attendant Profile", ["/attendant/profile", "View name, email, phone, role,", "account status & assigned areas.", "Change own password securely."], "#f8fafc", "#1d4ed8", "#1d4ed8")}

      <!-- Lane 2: Entry & Checkout -->
      <line x1="530" y1="205" x2="530" y2="235" class="edge" marker-end="url(#arrow)"/>
      ${box(355, 235, 350, 74, "Select Assigned Area (/attendant/operations)", ["Backend verifies attendant_areas on every request;", "unassigned areas strictly return HTTP 403"], "#dbeafe", "#1d4ed8")}
      <line x1="530" y1="309" x2="530" y2="338" class="edge" marker-end="url(#arrow)"/>
      ${box(355, 338, 350, 78, "Vehicle Entry (P-04)", ["Lookup normalized plate -> match valid reservation", "OR register walk-in (no hijacking existing plate).", "Assign compatible slot -> issue TKT-xxxxx."], "#e2f3eb", "#006953")}
      <line x1="530" y1="416" x2="530" y2="446" class="edge" marker-end="url(#arrow)"/>
      ${box(355, 446, 350, 82, "Checkout & Payment (P-05)", ["Freeze checkout (Awaiting Payment, slot occupied).", "Calculate started-hour PKR fee using entry rate.", "Record Cash / Simulated Digital / Zero Fee -> Receipt."], "#fef3c7", "#b45309")}

      <!-- Lane 3: Slot Grid & Activity -->
      <line x1="895" y1="205" x2="895" y2="235" class="edge" marker-end="url(#arrow)"/>
      ${box(775, 235, 240, 105, "Slot Grid (/attendant/slots)", ["Inspect live Available, Reserved,", "Occupied & Inactive counts", "strictly for assigned areas"], "#ffffff", "#006953", "#006953")}
      <line x1="895" y1="340" x2="895" y2="375" class="edge" marker-end="url(#arrow)"/>
      ${box(775, 375, 240, 115, "My Activity (/attendant/activity)", ["View own entries, checkouts,", "payments & printable receipts", "in assigned areas only"], "#ffffff", "#142e30", "#142e30")}

      <!-- Join & Logout -->
      <line x1="165" y1="355" x2="165" y2="575" class="edge-dash"/>
      <line x1="530" y1="528" x2="530" y2="575" class="edge"/>
      <line x1="895" y1="490" x2="895" y2="575" class="edge-dash"/>
      <line x1="165" y1="575" x2="895" y2="575" stroke="#142e30" stroke-width="3"/>
      <line x1="530" y1="575" x2="530" y2="604" class="edge" marker-end="url(#arrow)"/>
      ${pill(405, 604, 250, 36, "Logout (Revoke Session & Cookie)", "#f1f5f9", "#142e30")}
      `
    ),
  },

  // FIGURE 8: Administrator Activity Diagram
  {
    file: "fig08_admin_activity.png",
    w: 1060,
    h: 590,
    svg: wrapSvg(
      1060,
      590,
      "Figure 8 — Administrator Activity Diagram",
      "Administrative oversight, guarded configuration changes, account provisioning, records filtering, and Asia/Karachi reporting.",
      `
      <circle cx="530" cy="108" r="11" fill="#142e30"/>
      <line x1="530" y1="119" x2="530" y2="146" class="edge" marker-end="url(#arrow)"/>
      ${pill(330, 146, 400, 38, "Log In as Administrator -> Open Dashboard (/admin)", "#f1f5f9", "#142e30")}
      <line x1="530" y1="184" x2="530" y2="212" class="edge"/>
      <line x1="145" y1="212" x2="915" y2="212" stroke="#142e30" stroke-width="3"/>

      <!-- 4 Parallel Admin Capabilities -->
      <line x1="145" y1="212" x2="145" y2="242" class="edge" marker-end="url(#arrow)"/>
      ${box(35, 242, 220, 195, "Areas, Slots & Rates", ["Create/edit areas & slots", "Set nonnegative PKR rates", "(future entries only)", "", "Guards:", "Block deactivate if live", "booking or session exists"], "#e2f3eb", "#006953", "#006953")}

      <line x1="400" y1="212" x2="400" y2="242" class="edge" marker-end="url(#arrow)"/>
      ${box(290, 242, 220, 195, "Accounts & Assignments", ["Create attendants with 1+", "active assigned area", "Update/revoke areas", "Activate/deactivate users", "(blocks driver w/ live claim)", "Revokes active sessions"], "#dbeafe", "#1d4ed8", "#1d4ed8")}

      <line x1="655" y1="212" x2="655" y2="242" class="edge" marker-end="url(#arrow)"/>
      ${box(545, 242, 220, 195, "Hold Setting & Records", ["Set reservation hold", "duration (5–60 min)", "", "Search/filter sessions,", "reservations & payments", "by area, status, date & ref"], "#fef3c7", "#b45309", "#b45309")}

      <line x1="915" y1="212" x2="915" y2="242" class="edge" marker-end="url(#arrow)"/>
      ${box(805, 242, 220, 195, "Dashboard & Reports", ["Live slot totals + revenue", "by local date (Asia/Karachi)", "", "Date-range entries,", "completions & paid totals", "separate from live occupancy", "+ optional CSV export"], "#ffffff", "#142e30", "#142e30")}

      <line x1="145" y1="437" x2="145" y2="480" class="edge-dash"/>
      <line x1="400" y1="437" x2="400" y2="480" class="edge-dash"/>
      <line x1="655" y1="437" x2="655" y2="480" class="edge-dash"/>
      <line x1="915" y1="437" x2="915" y2="480" class="edge-dash"/>
      <line x1="145" y1="480" x2="915" y2="480" stroke="#142e30" stroke-width="3"/>
      <line x1="530" y1="480" x2="530" y2="510" class="edge" marker-end="url(#arrow)"/>
      ${pill(370, 510, 320, 38, "History Preserved Permanently (IR-06) · Logout", "#f1f5f9", "#142e30")}
      `
    ),
  },

  // FIGURE 9: Reservation Workflow (Transactional & Concurrency-Safe)
  {
    file: "fig09_reservation_workflow.png",
    w: 1040,
    h: 640,
    svg: wrapSvg(
      1040,
      640,
      "Figure 9 — Transactional Reservation Workflow & Lock Protocol",
      "Prevents double-booking and races with area deactivation via deterministic row locks and live_claims unique keys.",
      `
      <circle cx="520" cy="108" r="10" fill="#006953"/>
      <line x1="520" y1="118" x2="520" y2="142" class="edge" marker-end="url(#arrow)"/>
      ${pill(260, 142, 520, 38, "1. Lock parking_areas (FOR UPDATE) -> Expire overdue holds (now >= expires_at)")}
      <line x1="520" y1="180" x2="520" y2="206" class="edge" marker-end="url(#arrow)"/>
      ${pill(260, 206, 520, 38, "2. Lock parking_slots -> Lock vehicles -> Check live_claims (FOR UPDATE)")}
      <line x1="520" y1="244" x2="520" y2="274" class="edge" marker-end="url(#arrow)"/>
      ${diamond(520, 314, 185, 40, "Area/slot/vehicle active, owned,", "type matches, zero live_claims?")}

      <!-- No branch -->
      <path d="M705 314 L785 314" class="edge-danger" marker-end="url(#arrow-danger)"/>
      <text x="742" y="305" text-anchor="middle" class="lbl">No</text>
      ${box(785, 274, 215, 80, "Rollback & Reject (409/403)", ["No booking or claim saved;", "clear conflict message shown"], "#fef2f2", "#b91c1c")}

      <!-- Yes branch -->
      <line x1="520" y1="354" x2="520" y2="386" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="542" y="375" class="lbl">Yes</text>
      ${box(215, 386, 610, 82, "3. Single Atomic Database Commit", [
        "Insert reservations (status=confirmed, expires_at = now + setting hold_minutes, snapshots) + RES-xxxxx",
        "Insert live_claims (UQ vehicle_id, UQ slot_id, claim_type=reservation) + reservation_confirmed notice"
      ], "#e2f3eb", "#006953")}

      <line x1="520" y1="468" x2="520" y2="500" class="edge" marker-end="url(#arrow)"/>
      <line x1="185" y1="500" x2="855" y2="500" stroke="#334155" stroke-width="2"/>
      <line x1="185" y1="500" x2="185" y2="528" class="edge" marker-end="url(#arrow)"/>
      <line x1="520" y1="500" x2="520" y2="528" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <line x1="855" y1="500" x2="855" y2="528" class="edge" marker-end="url(#arrow)"/>

      ${box(50, 528, 270, 74, "Owner Cancels Before Expiry", ["status = cancelled; delete live_claims;", "emit reservation_cancelled notice"], "#ffffff", "#b91c1c")}
      ${box(385, 528, 270, 74, "Attendant Checks Vehicle In", ["status = consumed; transfer live_claims", "to new parking_session + ticket"], "#e2f3eb", "#006953")}
      ${box(720, 528, 270, 74, "Hold Expires (now >= expires_at)", ["status = expired; delete live_claims;", "emit deduplicated expiry notice"], "#fef3c7", "#b45309")}
      `
    ),
  },

  // FIGURE 10: Vehicle Entry & Checkout Workflow
  {
    file: "fig10_entry_checkout_workflow.png",
    w: 1100,
    h: 640,
    svg: wrapSvg(
      1100,
      640,
      "Figure 10 — Vehicle Entry, Ticketing & Server Checkout Freeze Workflow",
      "Illustrates reserved vs. walk-in entry, atomic ticket creation, and idempotent server-time checkout freeze.",
      `
      <!-- Left Column: Entry -->
      <text x="275" y="108" text-anchor="middle" class="box-title">A. Vehicle Entry &amp; Ticket Issuance</text>
      ${pill(90, 122, 370, 36, "Attendant looks up normalized plate in assigned area", "#dbeafe", "#1d4ed8")}
      <line x1="275" y1="158" x2="275" y2="182" class="edge" marker-end="url(#arrow)"/>
      ${diamond(275, 214, 145, 32, "Known vehicle?")}
      <path d="M420 214 L460 214 L460 278 L420 278" class="edge-dash" marker-end="url(#arrow)"/>
      <text x="468" y="206" class="lbl-muted">No -> Register walk-in</text>
      <line x1="275" y1="246" x2="275" y2="270" class="edge" marker-end="url(#arrow)"/>
      ${diamond(275, 304, 155, 34, "Confirmed unexpired", "hold in SAME area?")}

      <!-- Branch: Yes reserved vs No walkin -->
      <line x1="160" y1="322" x2="145" y2="368" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="122" y="346" class="lbl">Yes</text>
      <line x1="390" y1="322" x2="405" y2="368" class="edge" marker-end="url(#arrow)"/>
      <text x="415" y="346" class="lbl">No (no other claim)</text>

      ${box(40, 368, 215, 76, "Reserved Entry", ["Use reserved slot; mark", "reservation consumed;", "transfer live_claims"], "#e2f3eb", "#006953")}
      ${box(290, 368, 225, 76, "Walk-In Entry", ["Reject if other-area claim;", "pick compatible free slot;", "insert live_claims(session)"], "#dbeafe", "#1d4ed8")}

      <line x1="147" y1="444" x2="220" y2="486" class="edge" marker-end="url(#arrow)"/>
      <line x1="402" y1="444" x2="330" y2="486" class="edge" marker-end="url(#arrow)"/>

      ${box(65, 486, 420, 106, "Atomic Entry Commit (FR-21, FR-22)", [
        "• Snapshot current hourly_rate, area name/location, slot & plate",
        "• Create parking_sessions (status = active, entry_time = server UTC)",
        "• Generate unique parking_tickets (TKT-xxxxx); slot is now Occupied",
        "• On conflict/error: full rollback (zero orphan tickets)"
      ], "#ffffff", "#006953")}

      <!-- Divider -->
      <line x1="555" y1="98" x2="555" y2="610" stroke="#cbd5e1" stroke-width="1.5" stroke-dasharray="6 4"/>

      <!-- Right Column: Checkout Freeze -->
      <text x="825" y="108" text-anchor="middle" class="box-title">B. Server-Side Checkout Freeze (FR-24–26)</text>
      ${pill(630, 122, 390, 36, "Attendant retrieves live ticket/plate in assigned area", "#fef3c7", "#b45309")}
      <line x1="825" y1="158" x2="825" y2="186" class="edge" marker-end="url(#arrow)"/>
      ${diamond(825, 224, 155, 38, "Session already", "Awaiting Payment?")}

      <!-- Already awaiting payment -->
      <path d="M980 224 L1035 224 L1035 450 L985 450" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="995" y="214" class="lbl">Yes (Idempotent)</text>

      <!-- Active -> freeze -->
      <line x1="825" y1="262" x2="825" y2="294" class="edge" marker-end="url(#arrow)"/>
      <text x="845" y="282" class="lbl">No (Active)</text>
      ${box(615, 294, 420, 106, "Freeze First Server Checkout (UTC)", [
        "• checkout_time = server utcnow() (never client time)",
        "• duration_seconds = max(0, checkout_time - entry_time)",
        "• billed_hours = 0 if 0s else ceil(duration_seconds / 3600)",
        "• fee_amount = hourly_rate_snapshot × billed_hours (PKR)"
      ], "#ffffff", "#b45309")}

      <line x1="825" y1="400" x2="825" y2="432" class="edge" marker-end="url(#arrow)"/>
      ${box(615, 432, 370, 74, "Status -> Awaiting Payment", ["Retain live_claims: slot STAYS Occupied!", "Repeated checkout returns identical frozen time & fee."], "#fef3c7", "#b45309")}
      <line x1="800" y1="506" x2="800" y2="538" class="edge-accent" marker-end="url(#arrow-accent)"/>
      ${pill(650, 538, 300, 40, "Proceed to Payment Workflow (Figure 11)", "#e2f3eb", "#006953")}
      `
    ),
  },

  // FIGURE 11: Payment & Settlement Workflow
  {
    file: "fig11_payment_workflow.png",
    w: 1060,
    h: 620,
    svg: wrapSvg(
      1060,
      620,
      "Figure 11 — Atomic Payment Settlement & Rollback Workflow",
      "Enforces exact full amount, Cash / Simulated Digital / Zero Fee only (no cards/OTPs/gateways), single payment, and safe rollback.",
      `
      <circle cx="530" cy="108" r="10" fill="#1d4ed8"/>
      <line x1="530" y1="118" x2="530" y2="142" class="edge" marker-end="url(#arrow)"/>
      ${pill(250, 142, 560, 38, "Attendant submits payment for Awaiting Payment session in assigned area", "#dbeafe", "#1d4ed8")}
      <line x1="530" y1="180" x2="530" y2="210" class="edge" marker-end="url(#arrow)"/>
      ${diamond(530, 252, 210, 42, "Status=Awaiting Payment, exact full PKR,", "valid method & unique digital ref?")}

      <!-- Invalid branch -->
      <path d="M740 252 L805 252" class="edge-danger" marker-end="url(#arrow-danger)"/>
      <text x="772" y="242" text-anchor="middle" class="lbl">No</text>
      ${box(805, 206, 220, 92, "Reject (422 / 409)", ["Underpayment, duplicate ref,", "extra card/OTP fields, or", "already completed -> rejected.", "Slot stays Occupied."], "#fef2f2", "#b91c1c")}

      <!-- Valid branch -->
      <line x1="530" y1="294" x2="530" y2="326" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="554" y="315" class="lbl">Yes</text>

      ${box(205, 326, 650, 96, "Single Atomic Database Transaction (FR-28, IR-04, NFR-05)", [
        "1. Insert payments (UQ session_id, amount, method: cash | simulated_digital | zero_fee, UQ local_reference)",
        "2. Update parking_sessions (status = completed, completed_at = server UTC)",
        "3. Delete live_claims row for session -> Slot immediately returns to Available",
        "4. Emit deduplicated parking_completed in-app notification for registered driver"
      ], "#e2f3eb", "#006953")}

      <line x1="530" y1="422" x2="530" y2="452" class="edge" marker-end="url(#arrow)"/>
      ${diamond(530, 488, 130, 36, "DB commit", "succeeds?")}

      <!-- Commit OK -->
      <path d="M400 488 L325 488 L325 524" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="360" y="478" class="lbl">Yes</text>
      ${box(75, 524, 370, 68, "Settlement Complete", ["Display & print Payment Receipt (clearly labeling", "Cash / Simulated Digital / Zero Fee). Slot is Available."], "#e2f3eb", "#006953")}

      <!-- Commit Fail -->
      <path d="M660 488 L735 488 L735 524" class="edge-danger" marker-end="url(#arrow-danger)"/>
      <text x="695" y="478" class="lbl">No (Crash/Conflict)</text>
      ${box(615, 524, 370, 68, "Full Transaction Rollback", ["No payment row saved; session remains Awaiting Payment;", "live_claims intact -> slot stays Occupied."], "#fef2f2", "#b91c1c")}
      `
    ),
  },

  // FIGURE 12: Combined State Diagrams (Slot, Reservation, Parking Session)
  {
    file: "fig12_state_diagrams.png",
    w: 1120,
    h: 660,
    svg: wrapSvg(
      1120,
      660,
      "Figure 12 — Synchronized State Diagrams (Parking Slot, Reservation & Parking Session)",
      "Exact runtime states enforced by entities.py, live_claims, and domain services.",
      `
      <!-- Panel A: Parking Slot Effective States -->
      <rect x="32" y="96" width="1056" height="232" rx="10" fill="#ffffff" stroke="#cbd5e1"/>
      <text x="52" y="122" class="box-title">A. Parking Slot Effective States (Computed from area.is_active, slot.is_active &amp; live_claims)</text>

      <circle cx="88" cy="212" r="9" fill="#142e30"/>
      <line x1="97" y1="212" x2="148" y2="212" class="edge" marker-end="url(#arrow)"/>
      ${box(148, 182, 165, 60, "Available", ["Active & unclaimed"], "#e2f3eb", "#006953")}
      ${box(430, 128, 175, 58, "Reserved", ["live_claims(reservation)"], "#fef3c7", "#b45309")}
      ${box(430, 246, 175, 58, "Occupied", ["live_claims(session)"], "#fee2e2", "#b91c1c")}
      ${box(835, 182, 195, 60, "Inactive", ["slot or area inactive"], "#e2e8f0", "#475569")}

      <!-- Transitions -->
      <path d="M313 196 Q365 160 430 155" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="355" y="150" text-anchor="middle" class="lbl-muted">Confirm booking</text>
      <path d="M430 172 Q370 198 313 206" class="edge" marker-end="url(#arrow)"/>
      <text x="366" y="196" text-anchor="middle" class="lbl-muted">Cancel / Expire</text>

      <line x1="517" y1="186" x2="517" y2="246" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <rect x="526" y="206" width="112" height="16" rx="4" fill="#ffffff"/>
      <text x="582" y="218" text-anchor="middle" class="lbl-muted">Valid reserved entry</text>

      <path d="M313 226 Q365 262 430 272" class="edge" marker-end="url(#arrow)"/>
      <text x="350" y="274" text-anchor="middle" class="lbl-muted">Walk-in entry</text>

      <path d="M430 292 Q250 320 225 242" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <text x="275" y="314" text-anchor="middle" class="lbl-muted">Full payment + closure</text>

      <path d="M605 262 C665 245 665 305 605 288" class="edge-danger" marker-end="url(#arrow-danger)"/>
      <text x="720" y="280" text-anchor="middle" class="lbl-muted">Checkout (Awaiting Payment)</text>

      <path d="M313 212 L835 206" class="edge-dash" marker-end="url(#arrow)"/>
      <text x="725" y="196" text-anchor="middle" class="lbl-muted">Deactivate unclaimed slot/area</text>
      <path d="M835 224 L313 222" class="edge-dash" marker-end="url(#arrow)"/>
      <text x="725" y="240" text-anchor="middle" class="lbl-muted">Reactivate (area must be active)</text>

      <!-- Panel B: Reservation States -->
      <rect x="32" y="346" width="515" height="284" rx="10" fill="#ffffff" stroke="#cbd5e1"/>
      <text x="52" y="372" class="box-title">B. Reservation Lifecycle (reservations.status)</text>
      <circle cx="90" cy="495" r="9" fill="#142e30"/>
      <line x1="99" y1="495" x2="140" y2="495" class="edge" marker-end="url(#arrow)"/>
      ${box(140, 462, 145, 68, "Confirmed", ["Holds slot until", "expires_at"], "#fef3c7", "#b45309")}

      ${box(365, 398, 155, 52, "Consumed", ["Check-in completed"], "#e2f3eb", "#006953")}
      ${box(365, 470, 155, 52, "Cancelled", ["Owner cancelled"], "#fee2e2", "#b91c1c")}
      ${box(365, 542, 155, 52, "Expired", ["now >= expires_at"], "#e2e8f0", "#475569")}

      <path d="M285 480 L365 424" class="edge-accent" marker-end="url(#arrow-accent)"/>
      <path d="M285 495 L365 495" class="edge" marker-end="url(#arrow)"/>
      <path d="M285 510 L365 568" class="edge" marker-end="url(#arrow)"/>

      <!-- Panel C: Parking Session States -->
      <rect x="573" y="346" width="515" height="284" rx="10" fill="#ffffff" stroke="#cbd5e1"/>
      <text x="593" y="372" class="box-title">C. Parking Session Lifecycle (parking_sessions.status)</text>
      <circle cx="615" cy="495" r="9" fill="#142e30"/>
      <line x1="624" y1="495" x2="652" y2="495" class="edge" marker-end="url(#arrow)"/>
      ${box(652, 462, 118, 66, "Active", ["Ticket issued;", "slot Occupied"], "#dbeafe", "#1d4ed8")}
      <line x1="770" y1="495" x2="808" y2="495" class="edge" marker-end="url(#arrow)"/>
      ${box(808, 456, 128, 78, "Awaiting Payment", ["Exit & fee frozen;", "slot Occupied"], "#fef3c7", "#b45309")}
      <line x1="936" y1="495" x2="968" y2="495" class="edge-accent" marker-end="url(#arrow-accent)"/>
      ${box(968, 462, 102, 66, "Completed", ["Paid; slot", "Available"], "#e2f3eb", "#006953")}

      <path d="M848 456 C848 418 896 418 896 456" class="edge-dash" marker-end="url(#arrow)"/>
      <text x="872" y="410" text-anchor="middle" class="lbl-muted">Repeat checkout (no change)</text>
      <text x="872" y="566" text-anchor="middle" class="lbl-muted">Payment failure rolls back to Awaiting Payment</text>
      `
    ),
  },
];

async function main() {
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ["--disable-crash-reporter"],
  });
  try {
    const context = await browser.newContext({ deviceScaleFactor: 2 });
    const page = await context.newPage();
    for (const d of DIAGRAMS) {
      await page.setViewportSize({ width: d.w, height: d.h });
      await page.setContent(`<!doctype html><html><body style="margin:0;padding:0;background:#fff;">${d.svg}</body></html>`);
      const outPath = path.join(OUT_DIR, d.file);
      await page.screenshot({ path: outPath, type: "png" });
      console.log(`Generated ${d.file} (${d.w}x${d.h} @2x)`);
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
