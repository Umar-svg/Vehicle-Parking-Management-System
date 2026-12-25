/**
 * End-to-End Remote Public HTTPS Verification in Real Google Chrome (Incognito Contexts)
 * Verifies every VPMS flow strictly through the Cloudflare public HTTPS URL without
 * modifying or deleting any existing legitimate database records.
 */
import { chromium } from "playwright-core";
import assert from "node:assert/strict";

const PUBLIC_URL = (process.env.REMOTE_PUBLIC_URL || "").replace(/\/$/, "");
const DEMO_PW = process.env.E2E_DEMO_PASSWORD || "";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD || "";
const CHROME_PATH = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";

assert.ok(PUBLIC_URL.startsWith("https://"), "REMOTE_PUBLIC_URL must be an https:// URL");
assert.ok(DEMO_PW.length >= 8 && ADMIN_PW.length >= 8, "Seed passwords must be passed via env");

const stamp = String(Date.now()).slice(-6);
const qaEmail = `remote.qa.${stamp}@vpms.test`;
const qaPass = `RemoteQA!${stamp}`;
const qaPlate = `RMT-${stamp.slice(-4)}`;
const qaPlateNorm = `RMT${stamp.slice(-4)}`;
const qaDigRef = `RMTDIG-${stamp}`;

const results = [];
function record(name, detail) {
  results.push({ name, status: "PASS", detail });
  console.log(`[PASS] ${name}: ${detail}`);
}

async function assertNoOverflow(page, label) {
  for (const width of [360, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    await page.waitForTimeout(150);
    const m = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }));
    assert.ok(
      m.scrollWidth <= m.innerWidth + 2,
      `[${label}] Horizontal overflow at ${width}px: ${m.scrollWidth} > ${m.innerWidth}`
    );
  }
  await page.setViewportSize({ width: 1280, height: 820 });
}

function attachAuditors(page, bucket) {
  page.on("pageerror", (err) => bucket.pageErrors.push(err.message));
  page.on("console", (msg) => {
    if (msg.type() === "error") {
      const txt = msg.text();
      // Ignore expected 401 when checking /api/auth/me before login
      if (!txt.includes("401")) bucket.consoleErrors.push(txt);
    }
  });
  page.on("request", (req) => {
    const u = req.url();
    if (u.startsWith("http://")) {
      bucket.mixedContent.push(u);
    }
  });
  page.on("response", (res) => {
    const status = res.status();
    const u = res.url();
    if (status >= 500) {
      bucket.serverErrors.push(`${status} ${u}`);
    }
  });
}

async function main() {
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ["--disable-crash-reporter"],
  });
  const version = browser.version();
  console.log(`Testing public HTTPS URL: ${PUBLIC_URL} using Google Chrome ${version}`);

  const audit = { pageErrors: [], consoleErrors: [], mixedContent: [], serverErrors: [] };

  try {
    // =========================================================================
    // CONTEXT 1 (Clean Incognito): Landing Page, Driver Registration, Login,
    // Cookies Audit, Vehicle, Search, Availability, Reservation, Logout
    // =========================================================================
    const ctx1 = await browser.newContext({ viewport: { width: 1280, height: 820 } });
    const page1 = await ctx1.newPage();
    attachAuditors(page1, audit);

    await page1.goto(PUBLIC_URL, { waitUntil: "networkidle" });
    const landingH1 = await page1.locator("h1").first().innerText();
    assert.ok(landingH1.length > 0, "Landing H1 missing");
    await assertNoOverflow(page1, "Public Landing Page");

    // Health check through public HTTPS proxy
    const health = await page1.evaluate(async () => {
      const r = await fetch("/api/health");
      return { status: r.status, body: await r.json() };
    });
    assert.equal(health.status, 200);
    assert.equal(health.body.status, "ok");
    assert.equal(health.body.database, "connected");
    record("Landing page & HTTPS /api/health", `H1="${landingH1}", DB=${health.body.database}, 360px/1280px OK`);

    // Navigate to /login -> Register as Driver
    await page1.goto(`${PUBLIC_URL}/login`, { waitUntil: "networkidle" });
    await page1.click('button[role="tab"]:has-text("Register as Driver")');
    await page1.fill("#auth-name", "Remote QA Driver");
    await page1.fill("#auth-phone", "0300-9998877");
    await page1.fill("#auth-email", qaEmail);
    await page1.fill("#auth-password", qaPass);
    await page1.click('button[type="submit"]');
    await page1.waitForSelector('text=Driver account created');
    record("User registration (public HTTPS)", `Created disposable driver ${qaEmail}`);

    // Log in as the newly registered driver
    await page1.fill("#auth-email", qaEmail);
    await page1.fill("#auth-password", qaPass);
    await page1.click('button[type="submit"]');
    await page1.waitForURL("**/driver");
    await page1.waitForSelector('h1:has-text("Find Parking")');

    // Verify Secure + HttpOnly + SameSite=Lax cookie over HTTPS!
    const cookies = await ctx1.cookies(PUBLIC_URL);
    const sessCookie = cookies.find(
      (c) => c.name === "vpms_session" || c.name.startsWith("vpms_session_t_")
    );
    assert.ok(sessCookie, "vpms_session cookie missing");
    assert.equal(sessCookie.httpOnly, true, "vpms_session must be HttpOnly");
    assert.equal(sessCookie.secure, true, "vpms_session must be Secure over HTTPS");
    assert.equal(sessCookie.sameSite, "Lax", "vpms_session must be SameSite=Lax");
    record("Login & HTTPS cookie security", `${sessCookie.name} HttpOnly=${sessCookie.httpOnly}, Secure=${sessCookie.secure}, SameSite=${sessCookie.sameSite}`);

    // Register disposable vehicle RMT-xxxx
    await page1.click('nav a:has-text("My Vehicles")');
    await page1.waitForURL("**/driver/vehicles");
    await page1.fill("#veh-plate", qaPlate);
    await page1.click('button:has-text("Add Vehicle")');
    await page1.waitForSelector(`text=${qaPlateNorm}`);
    record("Driver vehicle registration", `Registered ${qaPlate} -> normalized ${qaPlateNorm}`);

    // Driver dashboard: search Central Parking, view availability, reserve available Car slot
    await page1.click('nav a:has-text("Find Parking")');
    await page1.waitForURL("**/driver");
    await page1.fill("#drv-search", "Central");
    await page1.click('button:has-text("Search Areas")');
    await page1.waitForSelector('h3:has-text("Central Parking")');
    await page1.click('button:has-text("View Slots")');
    await page1.waitForSelector('button:has-text("Reserve Slot")');
    await assertNoOverflow(page1, "Driver Dashboard & Slot Grid");

    await page1.click('button:has-text("Reserve Slot") >> nth=0');
    await page1.waitForSelector('text=Active Reservation Hold');
    await page1.waitForSelector('text=Hold:');
    record("Driver dashboard, active areas, slots & reservation", `Reserved slot in Central Parking for ${qaPlateNorm} with live countdown`);

    // Verify driver blocked from /admin
    await page1.goto(`${PUBLIC_URL}/admin`, { waitUntil: "networkidle" });
    await page1.waitForSelector('h1:has-text("Access Denied")');

    // Logout & verify session revoked
    await page1.click('button:has-text("Logout")');
    await page1.waitForURL("**/login");
    const meAfterLogout = await page1.evaluate(async () => (await fetch("/api/auth/me")).status);
    assert.equal(meAfterLogout, 401, "Expected 401 after logout");
    record("Logout & session revocation", "Redirected to /login and /api/auth/me returned 401");
    await ctx1.close();

    // =========================================================================
    // CONTEXT 2 (Clean Incognito): Parking Attendant Dashboard, Reserved Entry,
    // Ticket, Wait >= 1.5s for PKR 100 fee, Checkout, Simulated Digital Payment
    // =========================================================================
    const ctx2 = await browser.newContext({ viewport: { width: 1280, height: 820 } });
    const page2 = await ctx2.newPage();
    attachAuditors(page2, audit);

    await page2.goto(`${PUBLIC_URL}/login`, { waitUntil: "networkidle" });
    await page2.fill("#auth-email", "attendant@vpms.local");
    await page2.fill("#auth-password", DEMO_PW);
    await page2.click('button[type="submit"]');
    await page2.waitForURL("**/attendant");
    await page2.waitForSelector('h1:has-text("Parking Attendant Dashboard")');
    await assertNoOverflow(page2, "Attendant Dashboard");

    // Verify dedicated Attendant Profile page
    await page2.click('nav a:has-text("Profile")');
    await page2.waitForURL("**/attendant/profile");
    await page2.waitForSelector('h1:has-text("Attendant Profile")');
    await page2.waitForSelector('text=Central Parking');
    await assertNoOverflow(page2, "Attendant Profile");

    // Navigate to Entry & Checkout Console
    await page2.click('nav a:has-text("Entry & Checkout")');
    await page2.waitForURL("**/attendant/operations");
    await page2.waitForSelector('h1:has-text("Attendant Operations Console")');
    await assertNoOverflow(page2, "Attendant Console");

    // Lookup our disposable reserved vehicle RMT-xxxx
    await page2.fill("#att-plate", qaPlate);
    await page2.click('button:has-text("Find Vehicle")');
    await page2.waitForSelector('text=Confirmed Reservation Matched');
    await page2.click('button:has-text("Confirm Entry & Issue Ticket")');
    await page2.waitForSelector('dialog[open] h1:has-text("Parking Ticket")');
    const ticketHeading = await page2.locator('dialog[open] h1').innerText();
    await page2.click('dialog[open] button:has-text("Close")');
    record("Attendant dashboard & vehicle entry", `Issued ${ticketHeading} for reserved ${qaPlateNorm}`);

    // Wait 1.6s so duration >= 1s -> 1 started hour * PKR 100.00 = PKR 100.00
    await page2.waitForTimeout(1600);

    // Filter Live Sessions strictly to our disposable plate so we never touch existing sessions (e.g. XYZ789)!
    await page2.fill("#att-sess-search", qaPlateNorm);
    await page2.click('button:has-text("Find Ticket")');
    await page2.waitForSelector(`tbody tr:has-text("${qaPlateNorm}")`);
    await page2.locator(`tbody tr:has-text("${qaPlateNorm}") button:has-text("Checkout")`).click();
    await page2.waitForSelector('button:has-text("Record Payment")');

    const feeVal = await page2.inputValue("#pay-amount");
    assert.equal(Number(feeVal), 100, `Expected PKR 100.00 fee for >=1s duration, got ${feeVal}`);
    record("Vehicle exit & fee calculation", `Frozen checkout for ${qaPlateNorm}: PKR ${feeVal} (1 started hr × PKR 100)`);

    // Record Simulated Digital payment with unique local reference
    await page2.click('label:has-text("Simulated Digital")');
    await page2.fill("#pay-ref", qaDigRef);
    await page2.click('button:has-text("Record Payment")');
    await page2.waitForSelector('dialog[open] h1:has-text("Payment Receipt")');
    await page2.waitForSelector(`dialog[open]:has-text("${qaDigRef}")`);
    await page2.waitForSelector('dialog[open]:has-text("Simulated Digital")');
    await page2.click('dialog[open] button:has-text("Close")');
    record("Payment recording & receipt", `Recorded PKR 100.00 Simulated Digital (${qaDigRef}); slot released`);

    await page2.click('button:has-text("Logout")');
    await page2.waitForURL("**/login");
    await ctx2.close();

    // =========================================================================
    // CONTEXT 3 (Clean Incognito): Driver History & Notifications Verification
    // =========================================================================
    const ctx3 = await browser.newContext({ viewport: { width: 1280, height: 820 } });
    const page3 = await ctx3.newPage();
    attachAuditors(page3, audit);

    await page3.goto(`${PUBLIC_URL}/login`, { waitUntil: "networkidle" });
    await page3.fill("#auth-email", qaEmail);
    await page3.fill("#auth-password", qaPass);
    await page3.click('button[type="submit"]');
    await page3.waitForURL("**/driver");

    await page3.click('nav a:has-text("History")');
    await page3.waitForURL("**/driver/history");
    await page3.waitForSelector(`tbody tr:has-text("${qaPlateNorm}")`);
    await page3.locator(`tbody tr:has-text("${qaPlateNorm}") button:has-text("Receipt")`).click();
    await page3.waitForSelector(`dialog[open]:has-text("${qaDigRef}")`);
    await page3.click('dialog[open] button:has-text("Close")');
    await assertNoOverflow(page3, "Driver History");

    await page3.click('nav a:has-text("Notifications")');
    await page3.waitForURL("**/driver/notifications");
    await page3.waitForSelector(`text=${qaPlateNorm}`);
    record("Parking history & in-app notifications", `History receipt (${qaDigRef}) and notifications verified for ${qaEmail}`);

    await page3.click('button:has-text("Logout")');
    await page3.waitForURL("**/login");
    await ctx3.close();

    // =========================================================================
    // CONTEXT 4 (Clean Incognito): Admin Dashboard, Records & Reports
    // =========================================================================
    const ctx4 = await browser.newContext({ viewport: { width: 1280, height: 820 } });
    const page4 = await ctx4.newPage();
    attachAuditors(page4, audit);

    await page4.goto(`${PUBLIC_URL}/login`, { waitUntil: "networkidle" });
    await page4.fill("#auth-email", "admin@vpms.local");
    await page4.fill("#auth-password", ADMIN_PW);
    await page4.click('button[type="submit"]');
    await page4.waitForURL("**/admin");
    await page4.waitForSelector('h1:has-text("Administrator Dashboard")');
    await assertNoOverflow(page4, "Admin Dashboard");

    await page4.click('nav a:has-text("Records")');
    await page4.waitForURL("**/admin/records");
    await page4.click('button[role="tab"]:has-text("Payments")');
    await page4.fill("#rec-q", qaDigRef);
    await page4.click('button:has-text("Filter")');
    await page4.waitForSelector(`tbody tr:has-text("${qaDigRef}")`);

    await page4.click('nav a:has-text("Reports")');
    await page4.waitForURL("**/admin/reports");
    await page4.waitForSelector('text=Current Live Occupancy Snapshot');
    await assertNoOverflow(page4, "Admin Reports");
    record("Admin dashboard, records & reports", `Verified payment ${qaDigRef} in Admin Records + live dashboard & reports (360px/1280px OK)`);

    await page4.click('button:has-text("Logout")');
    await page4.waitForURL("**/login");
    await ctx4.close();

    // =========================================================================
    // FINAL SECURITY & CONSOLE AUDIT
    // =========================================================================
    assert.equal(audit.mixedContent.length, 0, `Mixed-content HTTP requests detected: ${audit.mixedContent.join(", ")}`);
    assert.equal(audit.pageErrors.length, 0, `Uncaught page errors: ${audit.pageErrors.join("; ")}`);
    assert.equal(audit.consoleErrors.length, 0, `Console errors: ${audit.consoleErrors.join("; ")}`);
    assert.equal(audit.serverErrors.length, 0, `5xx API errors: ${audit.serverErrors.join("; ")}`);
    record("Console, network & mixed-content audit", "0 page errors, 0 console errors, 0 mixed-content HTTP requests, 0 5xx responses");

    console.log("REMOTE_QA_ARTIFACT=" + JSON.stringify({ qaEmail, qaPlateNorm, qaDigRef, chromeVersion: version, passedCount: results.length }));
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error("REMOTE E2E FAILURE:", err);
  process.exit(1);
});
