import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("login page passes CSP check, axe, overflow, and screenshot", async ({ page }) => {
  const cspViolations: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error" && /content security policy/i.test(msg.text())) {
      cspViolations.push(msg.text());
    }
  });

  await page.setViewportSize({ width: 1280, height: 800 });
  const response = await page.goto("/login", { waitUntil: "networkidle" });
  expect(response?.status()).toBe(200);

  const cspHeader = response?.headers()["content-security-policy"] ?? "";
  expect(cspHeader).toContain("https://accounts.google.com/gsi/client");
  expect(cspHeader).toContain("https://*.tile.openstreetmap.org");
  expect(cspHeader).toContain("object-src 'none'");
  expect(cspHeader).toContain("frame-ancestors 'none'");

  expect(cspViolations).toEqual([]);

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth
  );
  expect(overflow).toBe(false);

  const axeResults = await new AxeBuilder({ page }).analyze();
  expect(axeResults.violations).toEqual([]);

  await page.screenshot({
    path: "test-results/login-1280.png",
    fullPage: true,
  });
});

test("dashboard signed-out auth gate renders cleanly without 401 error walls", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/dashboard?role=donor", { waitUntil: "networkidle" });

  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth
  );
  expect(overflow).toBe(false);

  await expect(
    page.getByRole("heading", { name: /Sign in to open the donor dashboard/i })
  ).toBeVisible();

  const axeResults = await new AxeBuilder({ page }).analyze();
  expect(axeResults.violations).toEqual([]);

  await page.screenshot({
    path: "test-results/dashboard-signed-out-375.png",
    fullPage: true,
  });
});
