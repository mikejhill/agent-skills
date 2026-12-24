/** @file End-to-end and accessibility tests of the built app in each theme. */

import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test.describe("Word Counter", () => {
  test("counts words as the user types", async ({ page }) => {
    await page.goto("/");

    await page.getByLabel("Text").fill("one two three");

    await expect(page.getByText("Words: 3")).toBeVisible();
  });

  test("has no WCAG A or AA violations", async ({ page }) => {
    await page.goto("/");

    const results = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();

    expect(results.violations, "axe violations").toStrictEqual([]);
  });
});
