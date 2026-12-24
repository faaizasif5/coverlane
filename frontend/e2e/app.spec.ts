import { expect, type Page, test } from "@playwright/test";

const VENDOR = "Northwind Example Roofing LLC";
const PHONE = { width: 375, height: 812 };

test("a guest finds a vendor by its status or name", async ({ page }) => {
  await openDemo(page);
  await addVendor(page, "Harbor Example Plumbing", "hello@harbor.example");
  await addVendor(page, "Summit Example Electric", "team@summit.example");

  await openFromMenu(page, "Overview");
  await expect(metric(page, "Vendors")).toHaveText(/3/);
  await expect(metric(page, "Not checked yet")).toHaveText(/3/);
  await expect(metric(page, "Issues found")).toHaveText(/0/);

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
  await openDemo(page);
  const vendor = new URL(page.url()).pathname;
  await page
    .getByRole("listitem")
    .filter({ has: page.getByRole("heading", { name: "Expired policy" }) })
    .getByRole("button")
    .click();
  await expect(page.getByText("Ready to review").first()).toBeVisible();
  const check = new URL(page.url()).pathname;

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
      "/sign-in",
      "/demo-ended",
      "/welcome",
      "/dashboard",
      "/vendors",
      "/vendors/new",
      vendor,
      `${vendor}/edit`,
      check,
      `${check}/run`,
      "/settings",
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

async function openDemo(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
}

async function openFromMenu(page: Page, name: string) {
  await page
    .getByRole("navigation", { name: "Main" })
    .getByRole("link", { name })
    .click();
}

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
