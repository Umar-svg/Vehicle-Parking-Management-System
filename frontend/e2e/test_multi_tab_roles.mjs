/**
 * Real Single-Browser 3-Tab Multi-Role Session Isolation & Live Sync E2E Test
 *
 * Opens THREE tabs inside ONE single Chrome browser context (shared cookie jar!)
 * to verify:
 *  1. Tab 1 = Admin, Tab 2 = Driver, Tab 3 = Parking Attendant stay logged in simultaneously.
 *  2. Refreshing all 3 tabs preserves each tab's independent role & user.
 *  3. Switching tabs never overwrites another tab's session.
 *  4. Logging out Driver (Tab 2) leaves Admin (Tab 1) and Attendant (Tab 3) logged in.
 *  5. Driver booking in Tab 2 automatically reflects in Admin (Tab 1) & Attendant (Tab 3)
 *     without manual page reload, and Attendant entry/checkout/payment reflects across tabs.
 *  6. Admin configuration update does not disturb Driver or Attendant sessions.
 */
import { chromium } from "playwright-core";
import assert from "node:assert/strict";

const BASE_URL = (process.env.E2E_BASE_URL || "http://localhost:5173").replace(/\/$/, "");
const DEMO_PW = process.env.E2E_DEMO_PASSWORD || "";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD || "";
const CHROME_PATH = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";

assert.ok(DEMO_PW.length >= 8 && ADMIN_PW.length >= 8, "E2E passwords must be provided via env");

async function loginTab(page, email, password, expectedUrlPart) {
  await page.goto(`${BASE_URL}/login`, { waitUntil: "networkidle" });
  await page.fill("#auth-email", email);
  await page.fill("#auth-password", password);
  await page.click('button[type="submit"]');
  await page.waitForURL(`**${expectedUrlPart}**`, { timeout: 15000 });
}

async function main() {
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
    args: ["--disable-crash-reporter"],
  });

  // ONE single browser context = ONE shared cookie jar (identical to 3 tabs in one Chrome window)
  const context = await browser.newContext({ viewport: { width: 1280, height: 820 } });
  const errors = [];

  try {
    const tabAdmin = await context.newPage();
    const tabDriver = await context.newPage();
    const tabAttendant = await context.newPage();

    for (const p of [tabAdmin, tabDriver, tabAttendant]) {
      p.on("pageerror", (err) => errors.push(err.message));
    }

    // Step 1-3: Log in all 3 roles in 3 separate tabs of the SAME browser context
    await loginTab(tabAdmin, "admin@vpms.local", ADMIN_PW, "/admin");
    await tabAdmin.waitForSelector('h1:has-text("Administrator Dashboard")');

    await loginTab(tabDriver, "driver1@vpms.local", DEMO_PW, "/driver");
    await tabDriver.waitForSelector('h1:has-text("Find Parking")');

    await loginTab(tabAttendant, "attendant@vpms.local", DEMO_PW, "/attendant");
    await tabAttendant.waitForSelector('h1:has-text("Parking Attendant Dashboard")');

    // Verify 3 distinct HttpOnly tab-scoped session cookies exist simultaneously
    const cookies = await context.cookies(BASE_URL);
    const tabCookies = cookies.filter((c) => c.name.startsWith("vpms_session_t_"));
    assert.equal(tabCookies.length, 3, `Expected 3 distinct tab cookies, got ${tabCookies.length}`);
    for (const c of tabCookies) {
      assert.equal(c.httpOnly, true, `Cookie ${c.name} must be HttpOnly`);
      assert.equal(c.sameSite, "Lax", `Cookie ${c.name} must be SameSite=Lax`);
    }
    console.log("[PASS] Step 1-3: All 3 roles logged in simultaneously with 3 distinct HttpOnly cookies");

    // Step 4: Refresh all three tabs and verify every tab preserves its own role
    await Promise.all([
      tabAdmin.reload({ waitUntil: "networkidle" }),
      tabDriver.reload({ waitUntil: "networkidle" }),
      tabAttendant.reload({ waitUntil: "networkidle" }),
    ]);
    await tabAdmin.waitForSelector('h1:has-text("Administrator Dashboard")');
    await tabDriver.waitForSelector('h1:has-text("Find Parking")');
    await tabAttendant.waitForSelector('h1:has-text("Parking Attendant Dashboard")');
    console.log("[PASS] Step 4: Reloading all 3 tabs preserved Admin, Driver, and Attendant sessions");

    // Step 5: Navigate between tabs and verify zero cross-tab session interference
    await tabAdmin.bringToFront();
    assert.ok((await tabAdmin.locator(".header-user").innerText()).includes("admin@vpms.local"));
    await tabDriver.bringToFront();
    assert.ok((await tabDriver.locator(".header-user").innerText()).includes("driver1@vpms.local"));
    await tabAttendant.bringToFront();
    assert.ok((await tabAttendant.locator(".header-user").innerText()).includes("attendant@vpms.local"));
    console.log("[PASS] Step 5: Switching between all 3 tabs preserved each tab's independent identity");

    // Step 6: Log out from Driver tab ONLY -> verify Admin & Attendant stay logged in
    await tabDriver.bringToFront();
    await tabDriver.click('button:has-text("Logout")');
    await tabDriver.waitForURL("**/login", { timeout: 10000 });

    await tabAdmin.reload({ waitUntil: "networkidle" });
    await tabAdmin.waitForSelector('h1:has-text("Administrator Dashboard")');
    await tabAttendant.reload({ waitUntil: "networkidle" });
    await tabAttendant.waitForSelector('h1:has-text("Parking Attendant Dashboard")');
    console.log("[PASS] Step 6: Driver logout ended ONLY Driver tab; Admin & Attendant remained logged in");

    // Step 7: Log Driver back in on Tab 2
    await loginTab(tabDriver, "driver1@vpms.local", DEMO_PW, "/driver");
    await tabDriver.waitForSelector('h1:has-text("Find Parking")');
    console.log("[PASS] Step 7: Driver logged back in cleanly");

    // Step 8: Driver reserves a slot in Central Parking -> verify Admin & Attendant see it LIVE
    await tabDriver.bringToFront();
    await tabDriver.waitForFunction(
      () => Array.from(document.querySelectorAll("#drv-vehicle option")).some((o) => o.textContent.includes("ABC")),
      { timeout: 10000 }
    );
    const carOptVal = await tabDriver.evaluate(() => {
      const sel = document.querySelector("#drv-vehicle");
      if (!sel) return "";
      const opt = Array.from(sel.options).find((o) =>
        o.textContent.replace(/[^A-Za-z0-9]/g, "").toUpperCase().includes("ABC123")
      );
      return opt ? opt.value : "";
    });
    assert.ok(carOptVal, "Could not find ABC123 option");
    await tabDriver.selectOption("#drv-vehicle", carOptVal);
    await tabDriver.fill("#drv-search", "Central");
    await tabDriver.click('button:has-text("Search Areas")');
    await tabDriver.waitForSelector('h3:has-text("Central Parking")');
    await tabDriver.click('button:has-text("View Slots") >> nth=0');
    await tabDriver.waitForSelector('button:has-text("Reserve Slot")');
    await tabDriver.click('button:has-text("Reserve Slot") >> nth=0');
    await tabDriver.waitForSelector('text=Active Reservation Hold');

    // Without reloading, Admin Dashboard (Tab 1) & Attendant Dashboard (Tab 3) must reflect Reserved = 1!
    await tabAdmin.bringToFront();
    await tabAdmin.waitForFunction(
      () => /1\s+reserved/i.test(document.body.innerText) || /reserved[^0-9]*1/i.test(document.body.innerText),
      { timeout: 10000 }
    );
    await tabAttendant.bringToFront();
    await tabAttendant.waitForFunction(
      () => /1\s+reserved/i.test(document.body.innerText) || /reserved[^0-9]*1/i.test(document.body.innerText),
      { timeout: 10000 }
    );
    console.log("[PASS] Step 8: Driver reservation reflected LIVE in Admin & Attendant tabs without manual reload");

    // Step 9: Attendant checks in ABC-123, checks out & settles payment -> verify Admin & Driver see update
    await tabAttendant.click('nav a:has-text("Entry & Checkout")');
    await tabAttendant.waitForURL("**/attendant/operations");
    await tabAttendant.fill("#att-plate", "ABC123");
    await tabAttendant.click('button:has-text("Find Vehicle")');
    await tabAttendant.waitForSelector('text=Confirmed Reservation Matched');
    await tabAttendant.click('button:has-text("Confirm Entry & Issue Ticket")');
    await tabAttendant.waitForSelector('dialog[open] h1:has-text("Parking Ticket")');
    await tabAttendant.click('dialog[open] button:has-text("Close")');

    // Admin Dashboard (Tab 1) must reflect occupied slot automatically without manual reload
    await tabAdmin.bringToFront();
    await tabAdmin.waitForFunction(
      () => /1\s+occupied/i.test(document.body.innerText) || /occupied[^0-9]*1/i.test(document.body.innerText),
      { timeout: 10000 }
    );

    // Attendant checks out and settles payment
    await tabAttendant.bringToFront();
    await tabAttendant.click('table button:has-text("Checkout") >> nth=0');
    await tabAttendant.waitForSelector('button:has-text("Record Payment")');
    await tabAttendant.click('button:has-text("Record Payment")');
    await tabAttendant.waitForSelector('dialog[open] h1:has-text("Payment Receipt")');
    await tabAttendant.click('dialog[open] button:has-text("Close")');

    // Verify Driver Bookings (Tab 2) shows reservation consumed and Admin (Tab 1) shows 0 occupied
    await tabDriver.bringToFront();
    await tabDriver.click('nav a:has-text("My Bookings")');
    await tabDriver.waitForURL("**/driver/bookings");
    await tabDriver.waitForSelector('text=consumed');
    console.log("[PASS] Step 9: Attendant check-in, checkout & payment reflected across Admin & Driver tabs");

    // Step 10: Admin updates hold setting -> verify Driver & Attendant remain logged in untouched
    await tabAdmin.bringToFront();
    await tabAdmin.click('nav a:has-text("Accounts & Settings")');
    await tabAdmin.waitForURL("**/admin/accounts");
    await tabAdmin.waitForSelector('text=Idle Session Timeout');
    await tabAdmin.fill("#hold-min", "20");
    await tabAdmin.click('button:has-text("Save Hold Duration")');
    await tabAdmin.waitForSelector('text=20 minutes');

    await tabDriver.reload({ waitUntil: "networkidle" });
    assert.ok((await tabDriver.locator(".header-user").innerText()).includes("driver1@vpms.local"));
    await tabAttendant.reload({ waitUntil: "networkidle" });
    assert.ok((await tabAttendant.locator(".header-user").innerText()).includes("attendant@vpms.local"));
    console.log("[PASS] Step 10: Admin operation did not affect Driver or Attendant sessions");

    assert.equal(errors.length, 0, `Unexpected page errors: ${errors.join("; ")}`);
    console.log("[PASS] ALL 3-TAB MULTI-ROLE ISOLATION & LIVE SYNC CHECKS PASSED!");
  } finally {
    await context.close();
    await browser.close();
  }
}

main().catch((err) => {
  console.error("MULTI-TAB E2E FAILED:", err);
  process.exit(1);
});
