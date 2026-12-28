import { expect, type Page, test } from "@playwright/test";

import { openDemo, openFromMenu, openSample, tryDemo, VENDOR } from "./demo";

const PHONE = { width: 375, height: 812 };

test("a guest finds a vendor by its status or name", async ({ page }) => {
  await openDemo(page);
  await addVendor(page, "Harbor Example Plumbing", "hello@harbor.example");
  await addVendor(page, "Summit Example Electric", "team@summit.example");

  await openFromMenu(page, "Overview");
  await expect(metric(page, "Vendors")).toHaveText(/3/);
  await expect(metric(page, "Not checked yet")).toHaveText(/3/);
  await expect(metric(page, "Issues found")).toHaveText(/0/);
  await expect(metric(page, "No issues found, please review")).toHaveText(/0/);

  // A number leads to the vendors it counts.
  await metric(page, "Issues found").click();
  await expect(page.getByText("No vendors match")).toBeVisible();
  await page.getByRole("button", { name: "Show all vendors" }).click();
  await expect(rows(page)).toHaveCount(3);

  await page.getByRole("button", { name: /^Not checked yet/ }).click();
  await expect(rows(page)).toHaveCount(3);
  await page.getByRole("searchbox").fill("SUMMIT");
  await expect(rows(page)).toHaveCount(1);
  await expect(rows(page)).toContainText("Summit Example Electric");
  await expect(page.getByRole("status")).toHaveText("1 of 3 vendors");
  // An email address finds it too.
  await page.getByRole("searchbox").fill("harbor.example");
  await page.getByRole("link", { name: "Harbor Example Plumbing" }).click();
  await expect(
    page.getByRole("heading", { name: "Harbor Example Plumbing" }),
  ).toBeVisible();

  // Going back leads to the same list.
  await page.goBack();
  await expect(page.getByRole("searchbox")).toHaveValue("harbor.example");
  await expect(rows(page)).toHaveCount(1);
  expect(page.url()).not.toContain("harbor");
  // A number still leads to all the vendors it counts.
  await openFromMenu(page, "Overview");
  await metric(page, "Not checked yet").click();
  await expect(rows(page)).toHaveCount(3);
  await expect(page.getByRole("searchbox")).toHaveValue("");
});

test("a wrong address leads back to the app", async ({ page }) => {
  await openDemo(page);
  const title = page.getByRole("heading", { name: "This page does not exist" });
  const response = await page.goto("/vendor/1");
  expect(response?.status()).toBe(404);
  await expect(title).toBeVisible();
  await page.getByRole("link", { name: "Open the app" }).first().click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();

  const nobody = "00000000-0000-4000-8000-000000000000";
  for (const path of [
    `/vendors/${nobody}`,
    `/vendors/${nobody}/edit`,
    "/vendors/not-an-id",
    `/checks/${nobody}`,
    `/checks/${nobody}/run`,
  ]) {
    await page.goto(path);
    await expect(title, path).toBeVisible();
    await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
  }
});

test("a crash outside the app can be tried again", async ({ page }) => {
  await page.goto("/");
  const title = page.getByRole("heading", { level: 1 });
  const before = await title.textContent();
  // As if the connection was lost.
  await page.route("/", (route) =>
    route.request().method() === "POST" ? route.abort() : route.continue(),
  );
  await tryDemo(page);
  await expect(title).toHaveText("This page could not be loaded");
  await page.unroute("/");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(title).toHaveText(before ?? "");
  await tryDemo(page);
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
});

test("a click shows at once that a page is loading", async ({ page }) => {
  await openSample(page);
  await openFromMenu(page, "Vendors");
  const loading = page.getByRole("main").getByText("Loading…");

  for (const open of [
    () => page.getByRole("link", { name: VENDOR, exact: true }).click(),
    () => page.getByRole("link", { name: "Edit vendor" }).click(),
    () => page.getByRole("link", { name: "Cancel" }).click(),
    () => page.getByRole("link", { name: /^Coverage on/ }).click(),
    () => page.getByRole("link", { name: /^See each step/ }).click(),
  ]) {
    await page.waitForLoadState("networkidle");
    let release = () => {};
    const isReleased = new Promise<void>((resolve) => (release = resolve));
    // The pages themselves, but not what the browser loads ahead of time.
    await page.route("**/*_rsc=*", async (route) => {
      if (!route.request().headers()["next-router-prefetch"]) await isReleased;
      await route.continue();
    });
    await open();
    await expect(loading).toBeAttached();
    release();
    await expect(loading).toHaveCount(0);
    await page.unroute("**/*_rsc=*");
  }
  await expect(page.getByRole("heading", { name: "Steps" })).toBeVisible();
});

test("a phone shows a vendor's results before the samples", async ({
  page,
}) => {
  await page.setViewportSize(PHONE);
  await openDemo(page);
  const notice = page.getByRole("complementary", { name: "Demo" });
  await expect(notice).toContainText("Ends");
  // Two lines, on every page.
  expect((await notice.boundingBox())?.height).toBeLessThan(64);

  const samples = page.getByRole("region", { name: "Check a sample" });
  const checks = page.getByRole("region", { name: "Checks" });
  const isFirst = async (first: typeof samples, second: typeof samples) =>
    ((await first.boundingBox())?.y ?? 0) <
    ((await second.boundingBox())?.y ?? 0);
  // Without any check there is only one thing to do.
  expect(await isFirst(samples, checks)).toBe(true);

  await samples.getByRole("button").first().click();
  await expect(
    page.getByRole("button", { name: "Confirm fields" }),
  ).toBeVisible();
  await page
    .getByRole("navigation", { name: "Breadcrumb" })
    .getByRole("link", { name: VENDOR })
    .click();
  await expect(checks).toContainText("Coverage on");
  expect(await isFirst(checks, samples)).toBe(true);
  // The keyboard and a screen reader follow the same order.
  await page.getByRole("link", { name: "Edit vendor" }).focus();
  await page.keyboard.press("Tab");
  await expect(checks.getByRole("link").first()).toBeFocused();
});

test("the menu works by keyboard on a phone", async ({ page }) => {
  await page.setViewportSize(PHONE);
  await openDemo(page);

  const button = page.getByRole("button", { name: "Open menu" });
  await button.focus();
  await page.keyboard.press("Enter");
  const menu = page.getByRole("dialog", { name: "Menu" });
  await expect(menu).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(menu).toHaveCount(0);
  await expect(button).toBeFocused();

  await page.keyboard.press("Enter");
  await menu.getByRole("link", { name: "Settings" }).press("Enter");
  await expect(page.getByRole("heading", { name: "Settings" })).toBeVisible();
  await expect(menu).toHaveCount(0);
});

test("the keyboard can skip the menu", async ({ page }) => {
  await openDemo(page);
  await page.goto("/settings");
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("link", { name: "Skip to content" }),
  ).toBeFocused();
  await page.keyboard.press("Enter");
  // The next Tab goes to the first control of the page, not of the menu.
  await expect(page.getByRole("main")).toBeFocused();
});

test("no screen scrolls sideways", async ({ page }) => {
  await openSample(page);
  const check = new URL(page.url()).pathname;
  const vendor = await page
    .getByRole("link", { name: VENDOR, exact: true })
    .getAttribute("href");

  // The worst case: a name that has no place to break.
  const name = "A".repeat(150);
  await page.goto(`${vendor}/edit`);
  await page.getByLabel("Company name").fill(name);
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByRole("heading", { name })).toBeVisible();

  for (const width of [375, 768, 1024, 1280, 1536]) {
    await page.setViewportSize({ width, height: 812 });
    for (const path of [
      "/",
      "/privacy",
      "/terms",
      "/sign-in",
      "/demo-ended",
      "/welcome",
      "/dashboard",
      "/vendors",
      "/vendors/new",
      `${vendor}`,
      `${vendor}/edit`,
      check,
      `${check}/run`,
      "/settings",
      "/no-such-page",
    ]) {
      await page.goto(path);
      await expect(page.getByRole("heading").first()).toBeVisible();
      // Also inside the box of the vendor list, which would cut the rest off.
      const overflow = await page.evaluate(() =>
        [
          document.documentElement,
          ...document.querySelectorAll(":has(> table)"),
        ].map((box) => box.scrollWidth - box.clientWidth),
      );
      expect(Math.max(...overflow), `${path} at ${width} px`).toBe(0);
    }
  }
});

async function addVendor(page: Page, name: string, email: string) {
  await openFromMenu(page, "Vendors");
  await page.getByRole("link", { name: "Add vendor" }).click();
  await page.getByLabel("Company name").fill(name);
  await page.getByLabel("Contact email").fill(email);
  await page.getByRole("button", { name: "Add vendor" }).click();
  await expect(page.getByRole("heading", { name })).toBeVisible();
}

function metric(page: Page, name: string) {
  return page
    .getByRole("region", { name: "Summary" })
    .getByRole("link", { name: new RegExp(`${name}$`) });
}

/** Without the row of column titles. */
function rows(page: Page) {
  return page.getByRole("row").filter({ has: page.getByRole("cell") });
}
