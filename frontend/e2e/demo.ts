import { expect, type Page } from "@playwright/test";

/** The vendor that every demo starts with. */
export const VENDOR = "Northwind Example Roofing LLC";

/** The landing page offers it at its top and at its end. */
export async function tryDemo(page: Page) {
  await page.getByRole("button", { name: "Try the demo" }).first().click();
}

/** Opens the demo, where its vendor is shown first. */
export async function openDemo(page: Page) {
  await page.goto("/");
  await tryDemo(page);
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
}

/** Opens a sample whose fields wait for a person. */
export async function openSample(page: Page, name = "Expired policy") {
  await openDemo(page);
  await page
    .getByRole("listitem")
    .filter({ has: page.getByRole("heading", { name }) })
    .getByRole("button")
    .click();
  await expect(
    page.getByRole("button", { name: "Confirm fields" }),
  ).toBeEnabled();
}

/** Confirms the fields of the expired sample, which leads to an email. */
export async function openEmail(page: Page) {
  await openSample(page);
  await page
    .getByRole("group", { name: "Auto liability" })
    .getByLabel("Insurer", { exact: true })
    .fill("Placeholder Casualty Group");
  await page.getByRole("button", { name: "Confirm fields" }).click();
  await expect(
    page.getByRole("button", { name: "Approve and send" }),
  ).toBeEnabled();
}

export async function openFromMenu(page: Page, name: string) {
  await page
    .getByRole("navigation", { name: "Main" })
    .getByRole("link", { name })
    .click();
  await expect(page.getByRole("heading", { name, exact: true })).toBeVisible();
}

/** Starts another check in which something fails on purpose, from the steps of an earlier one. */
export async function breakCheck(page: Page, fault: string) {
  const start = page
    .getByRole("listitem")
    .filter({ has: page.getByRole("heading", { name: fault }) })
    .getByRole("button");
  // The address is the earlier check's only once its steps are open.
  await expect(start).toBeVisible();
  const previous = page.url();
  await start.click();
  await expect(page).not.toHaveURL(previous);
}

/** Unlike `page.reload()`, this does not wait for a page that never comes. */
export async function askToReload(page: Page) {
  await page.evaluate(() => setTimeout(() => window.location.reload()));
}

/** Waits until everything that follows a scroll or a new focus has been drawn. */
export async function settled(page: Page) {
  await page.evaluate(
    () =>
      new Promise((resolve) => {
        let frames = 0;
        const next = () =>
          (frames += 1) > 10 ? resolve(null) : requestAnimationFrame(next);
        next();
      }),
  );
}
