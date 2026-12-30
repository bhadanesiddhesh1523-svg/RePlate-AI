import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("interactive /demo works end-to-end across donor, ngo, volunteer, and admin", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/demo?role=donor", { waitUntil: "networkidle" });

  await expect(page.getByText("DEMO MODE")).toBeVisible();

  // Donor publishes a DEMO listing
  await page.getByLabel("Dish title").fill("Fresh Khichdi");
  await page.getByRole("button", { name: "Publish DEMO listing" }).click();
  await expect(page.getByText(/Published RB-DEMO-/)).toBeVisible();

  // Donor accepts a pending request
  await page.getByRole("button", { name: "Accept" }).first().click();
  await expect(page.getByText(/Allocated .* on RB-DEMO-/)).toBeVisible();

  const axeDonor = await new AxeBuilder({ page }).analyze();
  expect(axeDonor.violations).toEqual([]);

  // Switch to NGO -> filter -> request
  await page.getByRole("button", { name: "ngo" }).click();
  await expect(page.getByRole("heading", { name: /NGO Dispatch Desk/i })).toBeVisible();
  await page.getByRole("button", { name: /List fallback/i }).click();
  await page.getByLabel("Search DEMO listings").fill("RB-DEMO-102");
  await expect(page.locator("[aria-label^='Rescue ticket RB-DEMO-102']")).toBeVisible();

  // Switch to Volunteer -> advance through OTP handover
  await page.getByRole("button", { name: "volunteer" }).click();
  await expect(
    page.getByRole("heading", { name: /VOLUNTEER Dispatch Desk/i })
  ).toBeVisible();
  await page.getByRole("button", { name: "Advance delivery step" }).click(); // pickup_arrived
  await page.getByLabel(/Enter DEMO pickup OTP/).fill("482910");
  await page.getByRole("button", { name: "Advance delivery step" }).click(); // pickup_verified
  await page.getByRole("button", { name: "Advance delivery step" }).click(); // in_transit
  await page.getByLabel(/Enter DEMO drop-off OTP/).fill("739204");
  await page.getByRole("button", { name: "Advance delivery step" }).click(); // completed
  await expect(page.getByText(/DEMO delivery completed/i)).toBeVisible();

  // Switch to Admin (night surface) -> approve org & check audit log
  await page.getByRole("button", { name: "admin" }).click();
  await expect(page.getByRole("heading", { name: /ADMIN Dispatch Desk/i })).toBeVisible();
  await page.getByRole("button", { name: "Approve" }).first().click();
  await expect(page.getByText(/verification_approved/)).toBeVisible();

  const axeAdmin = await new AxeBuilder({ page }).analyze();
  expect(axeAdmin.violations).toEqual([]);

  await page.screenshot({
    path: "test-results/demo-admin-1280.png",
    fullPage: true,
  });
});

test("/demo has no horizontal overflow and passes axe at 375px", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/demo?role=donor", { waitUntil: "networkidle" });

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth
  );
  expect(overflow).toBe(false);

  const axeResults = await new AxeBuilder({ page }).analyze();
  expect(axeResults.violations).toEqual([]);

  await page.screenshot({
    path: "test-results/demo-donor-375.png",
    fullPage: true,
  });
});
