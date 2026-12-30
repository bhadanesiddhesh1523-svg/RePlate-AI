import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const VIEWPORTS = [
  { name: "375", width: 375, height: 812 },
  { name: "768", width: 768, height: 1024 },
  { name: "1280", width: 1280, height: 800 },
];

for (const vp of VIEWPORTS) {
  test(`landing page passes layout, content, axe, and screenshot at ${vp.width}px`, async ({
    page,
  }) => {
    await page.setViewportSize({ width: vp.width, height: vp.height });
    await page.goto("/", { waitUntil: "networkidle" });

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(overflow).toBe(false);

    await expect(
      page.getByRole("heading", {
        level: 1,
        name: "Food has a deadline. We keep track of it.",
      })
    ).toBeVisible();

    // Primary CTAs
    await expect(page.getByRole("link", { name: "List surplus food" }).first()).toBeVisible();
    await expect(page.getByRole("link", { name: "Find food to collect" }).first()).toBeVisible();
    await expect(page.getByRole("link", { name: "Volunteer for pickups" }).first()).toBeVisible();

    // Three DEMO RescueTickets with ticking clocks
    await expect(page.locator("[aria-label^='Rescue ticket RB-DEMO-']")).toHaveCount(3);
    await expect(page.getByRole("progressbar")).toHaveCount(3);

    // 5-stop timeline and 4 refusal statements
    await expect(page.getByRole("heading", { name: "How a rescue runs" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "What we refuse to do" })).toBeVisible();

    // Honest Nashik footer
    await expect(
      page.getByText("Pilot in preparation, Nashik. Demo data shown.")
    ).toBeVisible();

    const axeResults = await new AxeBuilder({ page }).analyze();
    expect(axeResults.violations).toEqual([]);

    await page.screenshot({
      path: `test-results/landing-${vp.name}.png`,
      fullPage: true,
    });
  });
}

test("landing page language switch toggles EN / HI / MR cleanly", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/", { waitUntil: "networkidle" });

  await page.getByRole("button", { name: "हिं" }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "hi");
  await expect(
    page.getByRole("heading", {
      level: 1,
      name: "भोजन की एक समय-सीमा होती है। हम उसका हिसाब रखते हैं।",
    })
  ).toBeVisible();

  await page.getByRole("button", { name: "मरा" }).click();
  await expect(page.locator("html")).toHaveAttribute("lang", "mr");
  await expect(
    page.getByRole("heading", {
      level: 1,
      name: "अन्नाला वेळमर्यादा असते. आम्ही तिची नोंद ठेवतो.",
    })
  ).toBeVisible();
});
