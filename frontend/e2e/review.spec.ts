import { expect, type Page, test } from "@playwright/test";

const PHONE = { width: 375, height: 812 };

test("the review counts what needs a person and leads to it", async ({
  page,
}) => {
  await openSample(page);
  const progress = page.getByRole("region", { name: "Progress" });
  await expect(progress).toContainText("23 of 24 filled in, 1 needs you");
  const policy = page.getByRole("group", { name: "Auto liability" });
  await expect(policy.getByText("Unclear")).toBeVisible();

  await progress.getByRole("button", { name: "Go to the next one" }).click();
  const insurer = policy.getByLabel("Insurer", { exact: true });
  await expect(insurer).toBeFocused();
  // The bar at the bottom must not cover the field that it leads to.
  const field = await boxOf(insurer);
  expect(field.y + field.height).toBeLessThan((await boxOf(progress)).y);

  await insurer.fill("Placeholder Casualty Group");
  await expect(policy.getByText("Changed by you")).toBeVisible();
  await expect(policy.getByText("Unclear")).toHaveCount(0);
  await expect(progress).toContainText("24 of 24 filled in");
  await expect(progress).not.toContainText("needs you");
  await expect(
    progress.getByRole("button", { name: "Go to the next one" }),
  ).toHaveCount(0);

  // Saying that a value is not there also settles it, without counting it as filled in.
  await insurer.fill("");
  await expect(progress).toContainText("23 of 24 filled in, 1 needs you");
  await policy.getByLabel("Not on the certificate: Insurer").check();
  await expect(progress).toContainText(
    "23 of 24 filled in, 1 not on the certificate",
  );
  await expect(progress).not.toContainText("needs you");
});

test("a phone shows the document or the fields and keeps both", async ({
  page,
}) => {
  await page.setViewportSize(PHONE);
  await openSample(page);
  const pages = page.getByRole("region", { name: "Pages of the certificate" });
  const insured = page.getByLabel("Insured", { exact: true });
  await insured.fill("Typed on a phone");
  await expect(pages).toBeHidden();

  const policy = page.getByRole("group", { name: "Umbrella" });
  await policy.getByRole("button", { name: /^Show on page 1 ?: Limit/ }).click();
  await expect(pages).toBeVisible();
  await expect(insured).toBeHidden();
  await expect(mark(page)).toBeInViewport();

  await page.getByRole("button", { name: "Fields", exact: true }).click();
  await expect(pages).toBeHidden();
  // Back at the same place, with everything that was typed.
  await expect(policy).toBeInViewport();
  await expect(insured).toHaveValue("Typed on a phone");

  await page.getByRole("button", { name: "Document", exact: true }).click();
  await expect(page.locator("canvas").first()).toBeVisible();
});

test("zooming keeps the mark on its text", async ({ page }) => {
  await openSample(page);
  await expect(page.locator("canvas").first()).toBeVisible();
  await page.getByLabel("Insured", { exact: true }).focus();
  await expect(mark(page)).toBeVisible();
  const before = await markOnPage(page);

  const zoomIn = page.getByRole("button", { name: "Zoom in" });
  await expect(page.getByText("100%")).toBeVisible();
  for (let step = 0; step < 3; step += 1) await zoomIn.click();
  await expect(page.getByText("200%")).toBeVisible();
  await expect(zoomIn).toBeDisabled();
  const enlarged = await markOnPage(page);
  expect(enlarged.pageWidth / before.pageWidth).toBeCloseTo(2, 1);
  expect(enlarged.x).toBeCloseTo(before.x, 1);
  expect(enlarged.y).toBeCloseTo(before.y, 1);

  await page.getByRole("button", { name: "Fit width" }).click();
  await expect(page.getByText("100%")).toBeVisible();
  expect((await markOnPage(page)).pageWidth).toBe(before.pageWidth);
});

test("a finished review compares the confirmed dates with the day", async ({
  page,
}) => {
  await openSample(page);
  await page
    .getByRole("group", { name: "Auto liability" })
    .getByLabel("Insurer", { exact: true })
    .fill("Placeholder Casualty Group");
  await page.getByRole("button", { name: "Confirm fields" }).click();

  const timeline = page.getByRole("region", { name: "Policy dates" });
  await expect(timeline).toContainText("Dec 1, 2026");
  await expect(
    timeline.getByRole("listitem").filter({ hasText: "General liability" }),
  ).toContainText("expired Feb 28, 2026");
  await expect(
    timeline.getByRole("listitem").filter({ hasText: "Umbrella" }),
  ).toContainText("until Jun 30, 2027");

  await page.getByRole("link", { name: "See each step, or break it" }).click();
  const read = page
    .getByRole("list", { name: "Steps" })
    .getByRole("listitem")
    .filter({ hasText: "Certificate read" });
  await expect(read).toContainText("later");
  // The time before a person decides is waiting, not work.
  await expect(
    page.getByRole("listitem").filter({ hasText: "Fields confirmed" }),
  ).not.toContainText("later");
  const details = page.getByRole("table", { name: "Technical details" });
  await expect(details).toBeHidden();
  await page.getByText("Technical details").first().click();
  await expect(details).toContainText("fields_extracted");
});

async function openSample(page: Page) {
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await page
    .getByRole("listitem")
    .filter({ has: page.getByRole("heading", { name: "Expired policy" }) })
    .getByRole("button")
    .click();
  await expect(
    page.getByRole("button", { name: "Confirm fields" }),
  ).toBeEnabled();
}

function mark(page: Page) {
  return page.locator("[data-evidence]").first();
}

async function boxOf(locator: ReturnType<Page["locator"]>) {
  const box = await locator.boundingBox();
  if (!box) throw new Error("Not visible");
  return box;
}

/** Where the mark lies on its page, as a part of the page's size. */
async function markOnPage(page: Page) {
  const onPage = await boxOf(page.locator("[data-page-number]").first());
  const marked = await boxOf(mark(page));
  return {
    pageWidth: onPage.width,
    x: (marked.x + marked.width / 2 - onPage.x) / onPage.width,
    y: (marked.y + marked.height / 2 - onPage.y) / onPage.height,
  };
}
