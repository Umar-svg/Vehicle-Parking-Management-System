/**
 * Full-stack Browser E2E & Responsive Viewport Test (TC-47 / NFR-07 + All 3 Roles)
 * Runs against live FastAPI + Vite using real installed Google Chrome and Microsoft Edge.
 */
import { chromium } from "playwright-core";
import assert from "node:assert/strict";

const BASE_URL = process.env.E2E_BASE_URL || "http://localhost:5174";
const DEMO_PW = process.env.E2E_DEMO_PASSWORD || "DemoPass123!";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD || "AdminPass123!";

const BROWSERS = [
  { name: "Google Chrome", channel: "chrome", path: "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" },
  { name: "Microsoft Edge", channel: "msedge", path: "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe" },
];

async function launchBrowser(browserInfo) {
  try {
    return await chromium.launch({
      executablePath: browserInfo.path,
      headless: true,
      args: ["--disable-crash-reporter"],
    });
  } catch {
    return await chromium.launch({
      channel: browserInfo.channel,
      headless: true,
      args: ["--disable-crash-reporter"],
    });
  }
}

async function assertNoHorizontalOverflow(page, label) {
  for (const width of [360, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    await page.waitForTimeout(150);
    const metrics = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth: window.innerWidth,
    }));
    assert.ok(
      metrics.scrollWidth <= metrics.innerWidth + 1,
      `[${label}] Horizontal overflow at ${width}px: scrollWidth=${metrics.scrollWidth} > innerWidth=${metrics.innerWidth}`
    );
  }
  await page.setViewportSize({ width: 1280, height: 800 });
}

async function runBrowserSuite(browserInfo, runIndex) {
  const browser = await launchBrowser(browserInfo);
  const version = browser.version();
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();

  const consoleErrors = [];
  page.on("pageerror", (err) => consoleErrors.push(err.message));

  try {
    // 1. Login page (P-01) at 360px & 1280px
    await page.goto(`${BASE_URL}/login`, { waitUntil: "networkidle" });
    await assertNoHorizontalOverflow(page, `${browserInfo.name} Login`);

    // 2. Driver flow (P-02): login -> search -> view slots -> reserve -> unauthorized /admin check -> logout
    const driverEmail = runIndex === 0 ? "driver1@vpms.local" : "driver2@vpms.local";
    const driverPlate = runIndex === 0 ? "ABC123" : "XYZ789";
    const walkinPlate = `WLK-90${runIndex}`;
    const digitalRef = `E2E-DIG-00${runIndex}`;

    await page.fill("#auth-email", driverEmail);
    await page.fill("#auth-password", DEMO_PW);
    await page.click('button[type="submit"]');
    await page.waitForURL("**/driver");
    await page.waitForSelector('h1:has-text("Find Parking")');
    await assertNoHorizontalOverflow(page, `${browserInfo.name} Driver Dashboard`);

    // Explicitly pick the target Car vehicle before searching and reserving
    const carOptionVal = await page.evaluate((plate) => {
      const sel = document.querySelector("#drv-vehicle");
      if (!sel) return "";
      const opt = Array.from(sel.options).find((o) =>
        o.textContent.replace(/[^A-Za-z0-9]/g, "").toUpperCase().includes(plate)
      );
      return opt ? opt.value : "";
    }, driverPlate);
    assert.ok(carOptionVal, `Could not find vehicle option for ${driverPlate}`);
    await page.selectOption("#drv-vehicle", carOptionVal);

    // Search Central Parking and view slots
    await page.fill("#drv-search", "Central");
    await page.click('button:has-text("Search Areas")');
    await page.waitForSelector('h3:has-text("Central Parking")');
    await page.click('button:has-text("View Slots")');
    await page.waitForSelector('button:has-text("Reserve Slot")');
    await page.click('button:has-text("Reserve Slot") >> nth=0');
    await page.waitForSelector('text=Active Reservation Hold');
    await page.waitForSelector('text=Hold:');

    // Driver unauthorized /admin route check (IR-01 / TC-49)
    await page.goto(`${BASE_URL}/admin`, { waitUntil: "networkidle" });
    await page.waitForSelector('h1:has-text("Access Denied")');

    // Logout
    await page.click('button:has-text("Logout")');
    await page.waitForURL("**/login");

    // 3. Attendant flow (Dashboard, Profile, Entry & Checkout P-04 & P-05)
    await page.fill("#auth-email", "attendant@vpms.local");
    await page.fill("#auth-password", DEMO_PW);
    await page.click('button[type="submit"]');
    await page.waitForURL("**/attendant");
    await page.waitForSelector('h1:has-text("Parking Attendant Dashboard")');
    await assertNoHorizontalOverflow(page, `${browserInfo.name} Attendant Dashboard`);

    // Check dedicated Attendant Profile page
    await page.click('nav a:has-text("Profile")');
    await page.waitForURL("**/attendant/profile");
    await page.waitForSelector('h1:has-text("Attendant Profile")');
    await page.waitForSelector('text=Central Parking');
    await assertNoHorizontalOverflow(page, `${browserInfo.name} Attendant Profile`);

    // Go to Entry & Checkout console
    await page.click('nav a:has-text("Entry & Checkout")');
    await page.waitForURL("**/attendant/operations");
    await page.waitForSelector('h1:has-text("Attendant Operations Console")');
    await assertNoHorizontalOverflow(page, `${browserInfo.name} Attendant Console`);

    // Lookup reserved driver plate
    await page.fill("#att-plate", driverPlate);
    await page.click('button:has-text("Find Vehicle")');
    await page.waitForSelector('text=Confirmed Reservation Matched');
    await page.click('button:has-text("Confirm Entry & Issue Ticket")');
    await page.waitForSelector('dialog[open] h1:has-text("Parking Ticket")');
    await page.click('dialog[open] button:has-text("Close")');

    // Walk-in registration & check-in
    await page.fill("#att-plate", walkinPlate);
    await page.click('button:has-text("Find Vehicle")');
    await page.waitForSelector('button:has-text("Register Walk-in Vehicle")');
    await page.click('button:has-text("Register Walk-in Vehicle")');
    await page.waitForSelector('button:has-text("Confirm Entry & Issue Ticket")');
    await page.click('button:has-text("Confirm Entry & Issue Ticket")');
    await page.waitForSelector('dialog[open] h1:has-text("Parking Ticket")');
    await page.click('dialog[open] button:has-text("Close")');

    // Checkout first live session (zero-fee if 0s elapsed, or 1hr PKR 100 if >=1s elapsed!)
    await page.click('table button:has-text("Checkout") >> nth=0');
    await page.waitForSelector('button:has-text("Record Payment")');

    const feeInputVal = await page.inputValue("#pay-amount");
    if (Number(feeInputVal) > 0) {
      await page.click('label:has-text("Simulated Digital")');
      await page.fill("#pay-ref", digitalRef);
    }
    await page.click('button:has-text("Record Payment")');
    await page.waitForSelector('dialog[open] h1:has-text("Payment Receipt")');
    await assertNoHorizontalOverflow(page, `${browserInfo.name} Checkout & Receipt`);
    await page.click('dialog[open] button:has-text("Close")');

    await page.click('button:has-text("Logout")');
    await page.waitForURL("**/login");

    // 4. Admin flow (P-03): login -> dashboard -> areas -> reports at 360px & 1280px
    await page.fill("#auth-email", "admin@vpms.local");
    await page.fill("#auth-password", ADMIN_PW);
    await page.click('button[type="submit"]');
    await page.waitForURL("**/admin");
    await page.waitForSelector('h1:has-text("Administrator Dashboard")');
    await assertNoHorizontalOverflow(page, `${browserInfo.name} Admin Dashboard`);

    await page.click('nav a:has-text("Reports")');
    await page.waitForSelector('h1:has-text("Parking Reports")');
    await page.waitForSelector('text=Current Live Occupancy Snapshot');
    await assertNoHorizontalOverflow(page, `${browserInfo.name} Admin Reports`);

    assert.equal(consoleErrors.length, 0, `Page errors in ${browserInfo.name}: ${consoleErrors.join("; ")}`);
    console.log(`[PASS] ${browserInfo.name} (${version}): All 3 roles E2E + 360px & 1280px responsive checks passed!`);
  } finally {
    await browser.close();
  }
}

async function main() {
  const only = (process.env.E2E_BROWSERS || "all").toLowerCase();
  const list =
    only === "chrome"
      ? [BROWSERS[0]]
      : only === "edge"
        ? [BROWSERS[1]]
        : BROWSERS;
  for (let i = 0; i < list.length; i++) {
    await runBrowserSuite(list[i], i);
  }
}

main().catch((err) => {
  console.error("E2E FAILURE:", err);
  process.exit(1);
});
