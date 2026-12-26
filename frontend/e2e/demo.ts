import type { Page } from "@playwright/test";

/** The landing page offers it at its top and at its end. */
export async function tryDemo(page: Page) {
  await page.getByRole("button", { name: "Try the demo" }).first().click();
}
