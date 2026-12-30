import { expect, type Locator, type Page, test } from "@playwright/test";

import { openDemo, openEmail, openFromMenu, openSample, VENDOR } from "./demo";

test("a list has a button for what waits for a person", async ({ page }) => {
  await openSample(page);
  const check = new URL(page.url()).pathname;
  const vendor = await backLink(page).getAttribute("href");

  await page.goto(`${vendor}`);
  const checks = page.getByRole("region", { name: "Checks" });
  await expect(checks).toContainText("Ready to review");
  await checks.getByRole("link", { name: /^Review/ }).click();
  await expect(page).toHaveURL(check);

  // The rest of the row still opens the vendor.
  for (const list of ["Overview", "Vendors"]) {
    await openFromMenu(page, list);
    const review = page
      .getByRole("main")
      .getByRole("link", { name: /^Review/ });
    await expect(review).toHaveAccessibleName(`Review ${VENDOR}`);
    await review.click();
    await expect(page).toHaveURL(check);
  }
});

test("a finished check can be viewed, and leads to the next one", async ({
  page,
}) => {
  await openEmail(page);
  await page.getByRole("button", { name: "Approve and send" }).click();
  await expect(page.getByText("Finished", { exact: true })).toBeVisible();
  const next = page.getByRole("link", { name: /^Review the next one/ });
  // The link arrives after the rest of the page.
  await page.waitForLoadState("networkidle");
  await expect(next).toHaveCount(0);
  const finished = new URL(page.url()).pathname;

  await backLink(page).click();
  const checks = page.getByRole("region", { name: "Checks" });
  await expect(checks.getByRole("link", { name: /^View/ })).toHaveAttribute(
    "href",
    finished,
  );
  await expect(checks.getByRole("link", { name: /^Review/ })).toHaveCount(0);

  await openSampleOfNewVendor(page);
  const waiting = new URL(page.url()).pathname;
  await page.goto(finished);
  await expect(next).toHaveAccessibleName(
    "Review the next one: Harbor Example Plumbing",
  );
  await next.click();
  await expect(page).toHaveURL(waiting);
});

test("an older check of the same vendor is not forgotten", async ({ page }) => {
  await openEmail(page);
  const older = new URL(page.url()).pathname;
  const vendor = await backLink(page).getAttribute("href");
  await openSampleOf(page, `${vendor}`);

  // Both notes, because both checks are open.
  await page.goto(`${vendor}/edit`);
  await expect(page.getByText("A check is in progress")).toBeVisible();
  const waiting = page.getByText("An email waits for your decision");
  await expect(waiting).toBeVisible();
  await expect(page.getByText(/from when it was written/)).toBeVisible();
  await page.goBack();

  await page
    .getByRole("group", { name: "Auto liability" })
    .getByLabel("Insurer", { exact: true })
    .fill("Placeholder Casualty Group");
  await page.getByRole("button", { name: "Confirm fields" }).click();
  await page.getByRole("button", { name: "Approve and send" }).click();
  // Without its time, it would read like a link to the page that is open.
  const earlier = page.getByRole("link", {
    name: /^Review an earlier check: [A-Z][a-z]{2} \d+, \d+:\d{2} [AP]M$/,
  });
  await expect(earlier).toBeVisible();
  const finished = page.url();
  await page.setViewportSize({ width: 375, height: 812 });
  // The longest time, because the real one depends on when the test runs.
  const cutOff = await earlier.locator("span").evaluate((text) => {
    const time = text.querySelector("time");
    if (!time) throw new Error("It shows no time.");
    const shown = time.textContent;
    time.textContent = "Nov 30, 10:00 PM";
    const width = text.scrollWidth - text.clientWidth;
    time.textContent = shown;
    return width;
  });
  expect(cutOff).toBe(0);
  await earlier.click();
  await expect(page).toHaveURL(older);
  await page.setViewportSize({ width: 1280, height: 720 });

  await page.goto(`${vendor}/edit`);
  await expect(waiting).toBeVisible();
  await expect(page.getByText("A check is in progress")).toHaveCount(0);

  await openSampleOf(page, `${vendor}`);
  const newer = page.url();
  await page.goto(older);
  await page.getByRole("button", { name: "Approve and send" }).click();
  await page.getByRole("link", { name: /^Review a newer check: / }).click();
  await expect(page).toHaveURL(newer);

  // Another vendor comes first.
  await openSampleOfNewVendor(page);
  await page.goto(finished);
  await expect(page.getByRole("link", { name: /^Review / })).toHaveText(
    "Review the next one: Harbor Example Plumbing",
  );
});

test("every page below another has a button that leads back", async ({
  page,
}) => {
  await openSample(page);
  const check = new URL(page.url()).pathname;
  await page.getByRole("link", { name: /^See each step/ }).click();
  await expect(page.getByRole("heading", { name: "Steps" })).toBeVisible();

  await expect(backLink(page)).toHaveText("Back to the check");
  await backLink(page).click();
  await expect(page).toHaveURL(check);

  await expect(backLink(page)).toHaveText(`Back to ${VENDOR}`);
  await backLink(page).click();
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();

  await page.getByRole("link", { name: "Edit vendor" }).click();
  await expect(
    page.getByRole("heading", { name: "Edit vendor" }),
  ).toBeVisible();
  await expect(backLink(page)).toHaveText(`Back to ${VENDOR}`);
  await backLink(page).click();

  await expect(backLink(page)).toHaveText("All vendors");
  await backLink(page).click();
  await expect(page).toHaveURL("/vendors");
  await expect(backLink(page)).toHaveCount(0);
});

test("fields side by side line up, however long their labels are", async ({
  page,
}) => {
  await openSample(page, "Hidden instructions");
  // The longest label of all, with a badge that does not fit beside it.
  const pairs = [
    ["Limit per occurrence ($)", "Aggregate limit ($)", "General liability"],
    ["Holder is an additional insured", "Waiver of subrogation", "Other terms"],
  ] as const;
  for (const width of [375, 640, 1280, 1600]) {
    await page.setViewportSize({ width, height: 900 });
    for (const [left, right, group] of pairs) {
      const fields = page.getByRole("group", { name: group });
      const first = await boxOf(fields.getByLabel(left, { exact: true }));
      const second = await boxOf(fields.getByLabel(right, { exact: true }));
      const isBeside = second.x > first.x + first.width / 2;
      if (isBeside) expect(second.y, `${left}, ${width}`).toBe(first.y);
      else expect(second.y).toBeGreaterThan(first.y + first.height);
    }
  }
});

test("a dark computer changes nothing, because the app has no dark design", async ({
  page,
}) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await openSample(page);
  const insured = page.getByLabel("Insured", { exact: true });
  await expect(insured).toHaveCSS("background-color", "rgb(255, 255, 255)");
});

test("the edit page says what a change still affects", async ({ page }) => {
  await openDemo(page);
  const vendor = page.url();
  await page.goto(`${vendor}/edit`);
  const note = page.getByText("A check is in progress");
  await expect(page.getByLabel("Company name")).toBeVisible();
  await expect(note).toHaveCount(0);
  await openSampleOf(page, vendor);
  await page.goto(`${vendor}/edit`);
  await expect(note).toBeVisible();
  await expect(page.getByLabel("Company name")).toBeEditable();
});

test("the public pages say which document the app reads", async ({ page }) => {
  for (const path of ["/", "/sign-in"]) {
    await page.goto(path);
    await expect(page.getByRole("main")).toContainText("ACORD 25");
  }
});

/** The first control of the page itself, below the menu. */
function backLink(page: Page): Locator {
  return page.getByRole("main").getByRole("link", { name: /^(Back to|All) / });
}

async function openSampleOfNewVendor(page: Page) {
  await page.goto("/vendors/new");
  await page.getByLabel("Company name").fill("Harbor Example Plumbing");
  await page.getByLabel("Contact email").fill("hello@harbor.example");
  await page.getByRole("button", { name: "Add vendor" }).click();
  await startSample(page);
}

async function openSampleOf(page: Page, vendor: string) {
  await page.goto(vendor);
  await startSample(page);
}

async function startSample(page: Page) {
  await page
    .getByRole("listitem")
    .filter({ has: page.getByRole("heading", { name: "Expired policy" }) })
    .getByRole("button")
    .click();
  await expect(
    page.getByRole("button", { name: "Confirm fields" }),
  ).toBeVisible();
}

async function boxOf(locator: Locator) {
  const box = await locator.boundingBox();
  if (!box) throw new Error("It has no place on the page.");
  return box;
}
