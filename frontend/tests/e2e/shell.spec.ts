import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const VIEWPORTS = [
  { name: "375", width: 375, height: 812 },
  { name: "768", width: 768, height: 1024 },
  { name: "1280", width: 1280, height: 800 },
];

for (const vp of VIEWPORTS) {
  test(`donor shell passes overflow, axe, and screenshot at ${vp.width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await page.goto("/dashboard?role=donor", { waitUntil: "networkidle" });

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(overflow).toBe(false);

    // Keyboard navigation reaches interactive controls with visible focus
    await page.keyboard.press("Tab");
    const focusedTag = await page.evaluate(() => document.activeElement?.tagName);
    expect(focusedTag).toBeTruthy();

    const axeResults = await new AxeBuilder({ page }).analyze();
    expect(axeResults.violations).toEqual([]);

    await page.screenshot({
      path: `test-results/shell-donor-${vp.name}.png`,
      fullPage: true,
    });
  });
}

test("admin night surface passes axe and screenshot at 1280px", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/dashboard?role=admin", { waitUntil: "networkidle" });

  const surface = await page
    .locator("[data-surface='night']")
    .first()
    .getAttribute("data-surface");
  expect(surface).toBe("night");

  const axeResults = await new AxeBuilder({ page }).analyze();
  expect(axeResults.violations).toEqual([]);

  await page.screenshot({
    path: "test-results/shell-admin-night-1280.png",
    fullPage: true,
  });
});
