import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const WIDTHS = [
  { width: 320, height: 640 },
  { width: 375, height: 812 },
  { width: 390, height: 844 },
  { width: 768, height: 1024 },
  { width: 1024, height: 768 },
  { width: 1366, height: 768 },
  { width: 1920, height: 1080 },
];

const ROUTES = [
  { path: "/", name: "landing" },
  { path: "/login", name: "login" },
  { path: "/demo?role=donor", name: "demo-donor" },
  { path: "/demo?role=ngo", name: "demo-ngo" },
  { path: "/demo?role=volunteer", name: "demo-volunteer" },
  { path: "/demo?role=admin", name: "demo-admin" },
  { path: "/dashboard?role=donor", name: "dashboard-donor" },
  { path: "/dashboard?role=ngo", name: "dashboard-ngo" },
  { path: "/dashboard?role=volunteer", name: "dashboard-volunteer" },
  { path: "/dashboard?role=admin", name: "dashboard-admin" },
];

for (const route of ROUTES) {
  test(`${route.name} has zero horizontal overflow across all 7 widths`, async ({ page }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") {
        consoleErrors.push(msg.text());
      }
    });

    for (const vp of WIDTHS) {
      await page.setViewportSize(vp);
      await page.goto(route.path, { waitUntil: "networkidle" });

      const metrics = await page.evaluate(() => ({
        scrollWidth: document.documentElement.scrollWidth,
        innerWidth: window.innerWidth,
      }));
      expect(
        metrics.scrollWidth,
        `${route.path} overflowed at ${vp.width}px (scrollWidth=${metrics.scrollWidth}, innerWidth=${metrics.innerWidth})`
      ).toBeLessThanOrEqual(metrics.innerWidth);
    }

    // Filter expected unauthenticated 401 fetch noise on signed-out dashboard routes
    const unexpectedErrors = consoleErrors.filter(
      (txt) => !txt.includes("401 (Unauthorized)") && !txt.includes("Failed to load resource")
    );
    expect(unexpectedErrors, `Unexpected console errors on ${route.path}`).toEqual([]);
  });
}

test("login page passes axe and supports EN/HI/MR language switching", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/login", { waitUntil: "networkidle" });

  await expect(
    page.getByRole("heading", { level: 1, name: "Sign in to coordinate pickups" })
  ).toBeVisible();

  const axeResults = await new AxeBuilder({ page }).analyze();
  expect(axeResults.violations).toEqual([]);

  await page.getByRole("button", { name: "हिं" }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "hi");
  await expect(
    page.getByRole("heading", { level: 1, name: "पिकअप समन्वय के लिए साइन इन करें" })
  ).toBeVisible();

  await page.getByRole("button", { name: "मरा" }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "mr");
  await expect(
    page.getByRole("heading", { level: 1, name: "पिकअप समन्वयासाठी साइन इन करा" })
  ).toBeVisible();
});

test("dashboard auth gate blocks unauthenticated access and offers DEMO link", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/dashboard?role=admin", { waitUntil: "networkidle" });

  await expect(page.getByText(/Sign in to open the admin dashboard/i)).toBeVisible();
  await expect(page.getByRole("link", { name: "Explore interactive DEMO" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Sign in with Google" })).toBeVisible();
  // Verify no raw debug surface text leaks onto the dashboard
  await expect(page.getByText(/surface=night/)).toHaveCount(0);

  const axeResults = await new AxeBuilder({ page }).analyze();
  expect(axeResults.violations).toEqual([]);
});
