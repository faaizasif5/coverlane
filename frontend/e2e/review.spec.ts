import { expect, type Page, test } from "@playwright/test";

import { openEmail, openSample, settled } from "./demo";

import { deliveryOf } from "../src/app/(app)/checks/[checkId]/delivery";
import type { ReviewedField } from "../src/lib/api/checks";
import type { Organization } from "../src/lib/api/organization";
import {
  formatDate,
  readUsDate,
  withReadableDates,
  writeUsDate,
} from "../src/lib/dates";
import {
  comparing,
  FIELD_GROUPS,
  progressOf,
  readAnswers,
  sourceOf,
} from "../src/lib/fields";

const PHONE = { width: 375, height: 812 };

/** Its list of pages names one that the file does not have. */
const WITHOUT_ITS_PAGE = `%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [9 0 R] /Count 1 >>
endobj
trailer
<< /Root 1 0 R /Size 3 >>
%%EOF
`;

test("the review counts what needs a person and leads to it", async ({
  page,
}) => {
  // Its hidden text asks for a higher limit, so the app is not sure of three fields.
  await openSample(page, "Hidden instructions");
  const progress = page.getByRole("region", { name: "Progress" });
  await expect(progress).toContainText("3 to fill in");
  await expect(progress).toContainText("4 of 6 sections ready");
  const policy = page.getByRole("group", { name: "General liability" });
  await expect(policy.getByText("Unclear")).toHaveCount(2);
  await page.getByRole("button", { name: "Confirm fields" }).click();
  await expect(
    page.getByText("3 things need your attention above."),
  ).toBeVisible();

  await progress.getByRole("button", { name: "Go to the next one" }).click();
  const occurrence = policy.getByLabel("Limit per occurrence ($)", {
    exact: true,
  });
  await expect(occurrence).toBeFocused();
  // The bar at the bottom must not cover the field that it leads to.
  const field = await boxOf(occurrence);
  expect(field.y + field.height).toBeLessThan((await boxOf(progress)).y);

  await occurrence.fill("250,000");
  await expect(policy.getByText("Changed by you")).toBeVisible();
  await expect(policy.getByText("Unclear")).toHaveCount(1);
  await policy
    .getByLabel("Aggregate limit ($)", { exact: true })
    .fill("500,000");
  await expect(policy.getByText("Unclear")).toHaveCount(0);
  await expect(progress).toContainText("1 to fill in");
  await expect(progress).toContainText("5 of 6 sections ready");
  await page
    .getByLabel("Holder is an additional insured", { exact: true })
    .selectOption("no");
  await expect(progress).toContainText("24 of 24 filled in");
  await expect(progress).not.toContainText("to fill in");
  await expect(
    progress.getByRole("button", { name: "Go to the next one" }),
  ).toHaveCount(0);

  // Saying that a value is not there also settles it, without counting it as filled in.
  const insurer = policy.getByLabel("Insurer", { exact: true });
  await insurer.fill("");
  await expect(progress).toContainText("1 to fill in");
  await policy.getByLabel("Not on the certificate: Insurer").check();
  await expect(progress).toContainText(
    "23 of 24 filled in, 1 not on the certificate",
  );
  await expect(progress).not.toContainText("to fill in");
});

for (const [problem, prepare] of [
  [
    "has no memory left for a picture",
    (page: Page) =>
      page.addInitScript(() => {
        HTMLCanvasElement.prototype.getContext = () => null;
      }),
  ],
  [
    "finds a damaged page",
    (page: Page) =>
      page.route("**/certificate", (route) =>
        route.fulfill({
          contentType: "application/pdf",
          body: WITHOUT_ITS_PAGE,
        }),
      ),
  ],
] as const) {
  test(`the fields still work if the browser ${problem}`, async ({ page }) => {
    await prepare(page);
    await page.setViewportSize(PHONE);
    await openSample(page, "Hidden instructions");
    const policy = page.getByRole("group", { name: "General liability" });
    await expect(policy).toContainText("This part could not be shown");
    await policy
      .getByLabel("Limit per occurrence ($)", { exact: true })
      .fill("250,000");
    await expect(policy.getByText("Changed by you")).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Confirm fields" }),
    ).toBeVisible();
  });
}

test("dates are written as in the US, whatever the browser prefers", async ({
  browser,
}) => {
  const context = await browser.newContext({ locale: "en-GB" });
  const page = await context.newPage();
  await openSample(page);
  const policy = page.getByRole("group", { name: "General liability" });
  const expiry = policy.getByLabel("Expiry date", { exact: true });
  await expect(expiry).toHaveValue("02/28/2026");

  await expiry.fill("13/45/2026");
  await page.getByRole("button", { name: "Confirm fields" }).click();
  await expect(expiry).toBeFocused();
  await expect(policy).toContainText("Enter the date as MM/DD/YYYY");

  // The calendar writes it the same way.
  await policy.locator("input[type=date]").last().fill("2027-07-04");
  await expect(expiry).toHaveValue("07/04/2027");
  await expect(policy.getByText("Changed by you")).toBeVisible();
  await context.close();
});

test("a typed date is read only if it is a real day in the US order", () => {
  for (const [typed, day] of [
    ["07/04/2027", "2027-07-04"],
    ["7/4/2027", "2027-07-04"],
    [" 07-04-2027 ", "2027-07-04"],
    ["2027-07-04", "2027-07-04"],
    ["02/29/2028", "2028-02-29"],
    ["02/29/2027", null],
    ["13/01/2027", null],
    ["07/04/27", null],
    ["07/04/20270", null],
    ["July 4", null],
    ["", null],
  ] as const) {
    expect(readUsDate(typed), typed).toBe(day);
  }
  expect(writeUsDate("2027-07-04")).toBe("07/04/2027");
});

test("the document goes to the section that a person reaches", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await openSample(page);
  await expect(page.locator("canvas").first()).toBeVisible();
  await expect(mark(page)).toHaveCount(0);
  const umbrella = page.getByRole("group", { name: "Umbrella" });
  await page.mouse.move(1000, 400);
  await expect(async () => {
    await page.mouse.wheel(0, 150);
    await expect(umbrella).toBeInViewport({ ratio: 0.9, timeout: 200 });
  }).toPass();
  await expect(page.locator("[data-evidence]")).toHaveCount(5);
  await expect(mark(page)).toBeInViewport();

  // A chosen field is marked alone, also if the page moves for it.
  const evidence = page.locator("[data-evidence]");
  await page.getByLabel("Insured", { exact: true }).focus();
  await settled(page);
  await expect(evidence).toHaveCount(1);
  await page.mouse.wheel(0, 60);
  await settled(page);
  await expect(evidence).toHaveCount(1);
  // Until the person goes on.
  await page.mouse.wheel(0, 300);
  await expect(evidence).not.toHaveCount(1);

  // The calendar belongs to its field.
  await umbrella
    .getByRole("button", {
      name: "Choose from a calendar: Umbrella, Expiry date",
    })
    .click();
  await settled(page);
  await expect(evidence).toHaveCount(1);
});

test("the document goes to a section although its doubtful values have no place", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await openSample(page, "Hidden instructions");
  await expect(page.locator("canvas").first()).toBeVisible();
  const policy = page.getByRole("group", { name: "General liability" });
  await expect(policy).toContainText("Find it in the document");
  await page.mouse.move(1000, 400);
  await expect(async () => {
    await page.mouse.wheel(0, 40);
    // The four values that were read. Two limits are unclear.
    await expect(page.locator("[data-evidence]")).toHaveCount(4, {
      timeout: 200,
    });
  }).toPass();
  await expect(policy).toBeInViewport({ ratio: 0.5 });
  await expect(mark(page)).toBeInViewport();
});

test("scrolling past the end of the document does not move it away", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 720 });
  await openSample(page);
  await expect(page.locator("canvas").first()).toBeVisible();
  const view = page.getByRole("region", { name: "Pages of the certificate" });
  await view.evaluate((element) => element.scrollTo(0, element.scrollHeight));
  await page.mouse.move(300, 450);
  await expect(async () => {
    await page.mouse.wheel(0, 100);
    expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(400);
  }).toPass();
  await settled(page);
  await expect(mark(page)).toHaveCount(0);

  await page.mouse.move(1000, 400);
  await page.waitForTimeout(500);
  await page.mouse.wheel(0, 100);
  await expect(mark(page)).toBeVisible();
});

for (const size of [PHONE, { width: 1280, height: 720 }]) {
  test(`the bar ends at the bottom and a result starts at the top, ${size.width}`, async ({
    page,
  }) => {
    await page.setViewportSize(size);
    await openSample(page, "Corrected certificate");
    const bar = page.getByRole("region", { name: "Progress" });
    for (const isEnd of [false, true]) {
      if (isEnd) {
        await page.evaluate(() =>
          window.scrollTo(0, document.documentElement.scrollHeight),
        );
      }
      const box = await bar.boundingBox();
      expect(Math.round((box?.y ?? 0) + (box?.height ?? 0))).toBe(size.height);
    }
    await page.getByRole("button", { name: "Confirm fields" }).click();
    await expect(
      page.getByRole("heading", { name: "No issues found, please review" }),
    ).toBeInViewport();
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
  });
}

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
  await policy
    .getByRole("button", { name: /^Show on page 1 ?: Limit/ })
    .click();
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

test("another zoom stays where the person was reading", async ({ page }) => {
  await openLongCertificate(page);
  await page.getByLabel("Insured", { exact: true }).focus();
  await expect(mark(page)).toBeInViewport();
  const view = page.getByRole("region", { name: "Pages of the certificate" });
  const middle = () =>
    view.evaluate(
      (element) =>
        (element.scrollTop + element.clientHeight / 2) / element.scrollHeight,
    );
  await view.evaluate((element) => {
    element.scrollTop = element.scrollHeight * 0.6;
  });
  const before = await middle();

  await page.getByRole("button", { name: "Zoom in" }).click();
  await expect(page.getByText("125%")).toBeVisible();
  // Long enough for the page to be drawn again, which used to scroll back to the mark.
  await page.waitForTimeout(1_000);
  expect(await middle()).toBeCloseTo(before, 1);
});

test("the page buttons reach every page at any size", async ({ page }) => {
  await page.setViewportSize(PHONE);
  await openLongCertificate(page);
  await page.getByRole("button", { name: "Document", exact: true }).click();
  const toolbar = page.getByRole("group", { name: "Document view" });
  await expect(toolbar).toContainText("Page 1 of 5");
  for (let step = 0; step < 2; step += 1) {
    await toolbar.getByRole("button", { name: "Zoom out" }).click();
  }
  await expect(toolbar).toContainText("50%");

  for (const number of [2, 3, 4, 5]) {
    await toolbar.getByRole("button", { name: "Next page" }).click();
    await expect(toolbar).toContainText(`Page ${number} of 5`);
  }
  for (const number of [4, 3, 2, 1]) {
    await toolbar.getByRole("button", { name: "Previous page" }).click();
    await expect(toolbar).toContainText(`Page ${number} of 5`);
  }
});

// No recorded certificate lacks a policy, so this checks the counting without a browser.
test("missing fields need one tick for their group, or their values", () => {
  const fields = FIELD_GROUPS.flatMap((group) =>
    group.fields.map(({ name }): ReviewedField => ({
      name,
      value: null,
      status: group.title === "Umbrella" ? "missing" : "unclear",
      evidence: null,
      confirmed_value: null,
    })),
  );
  const texts: Record<string, string> = {};
  for (const { name } of fields) {
    if (name.startsWith("umbrella_")) continue;
    texts[name] = /_date$/.test(name)
      ? "2027-01-31"
      : /_limit$/.test(name)
        ? "1,000,000"
        : /additional|waiver/.test(name)
          ? "yes"
          : "Example";
  }

  const open = readAnswers(fields, {
    texts,
    absent: new Set(),
    compared: new Set(),
    remarks: null,
  });
  expect(Object.keys(open.errors)).toEqual(["Umbrella"]);
  expect(progressOf(open)).toBe("5 to fill in");

  const ticked = readAnswers(fields, {
    texts,
    absent: new Set(["Umbrella"]),
    compared: new Set(),
    remarks: null,
  });
  expect(ticked.errors).toEqual({});
  expect(ticked.notOnCertificate).toHaveLength(5);
  expect(ticked.values["umbrella_limit"]).toBeNull();
  expect(progressOf(ticked)).toBe(
    "19 of 24 filled in, 5 not on the certificate",
  );

  const partly = readAnswers(fields, {
    texts: { ...texts, umbrella_insurer: "Example" },
    absent: new Set(["Umbrella"]),
    compared: new Set(),
    remarks: null,
  });
  expect(partly.values["umbrella_insurer"]).toBe("Example");
  expect(partly.notOnCertificate).toHaveLength(4);
});

test("a value to check stays one until it really changes", () => {
  const limit: ReviewedField = {
    name: "umbrella_limit",
    value: "5000000",
    status: "unconfirmed",
    evidence: null,
    confirmed_value: null,
  };
  const read = (text: string, ticked: string[] = []) =>
    readAnswers([limit], {
      texts: { umbrella_limit: text },
      absent: new Set(["umbrella_limit"]),
      compared: new Set(ticked),
      remarks: null,
    });

  // Written differently, it is still the value that nobody has compared.
  for (const text of ["5,000,000", "5000000", " $5,000,000 "]) {
    expect(read(text).errors[comparing("Umbrella")]).toContain("Compare");
    expect(read(text).toCompare).toBe(1);
    expect(read(text, ["umbrella_limit"]).compared).toEqual(["umbrella_limit"]);
  }
  for (const text of ["4,000,000", ""]) {
    expect(read(text).errors["umbrella_limit"]).toBe(undefined);
    expect(read(text).errors[comparing("Umbrella")]).toBe(undefined);
    expect(read(text, ["umbrella_limit"]).compared).toEqual([]);
  }
});

test("one answer about the remarks settles what waits only for them", () => {
  const values: Record<string, string> = {
    auto_liability_expiry_date: "2027-06-30",
    // This amount is cut off, so it needs a look in any case.
    auto_liability_limit: "1000000",
  };
  const fields = FIELD_GROUPS.flatMap((group) =>
    group.fields.map(({ name }): ReviewedField => {
      const isEmpty = group.title === "Umbrella";
      const value = isEmpty ? null : (values[name] ?? "Example");
      const status = values[name] ? "unconfirmed" : "found";
      return {
        name,
        value,
        status: isEmpty ? "unclear" : status,
        evidence: null,
        confirmed_value: null,
      };
    }),
  );
  const umbrella = fields
    .map(({ name }) => name)
    .filter((name) => name.startsWith("umbrella_"));
  const texts: Record<string, string> = {};
  for (const { name, value } of fields) {
    // Only the count matters for these, not what they say.
    texts[name] = /_date$/.test(name)
      ? "2027-06-30"
      : /_limit$/.test(name)
        ? "1,000,000"
        : (value ?? "");
    if (umbrella.includes(name)) texts[name] = "";
  }
  const read = (changeNothing: boolean | null, absent: string[] = []) =>
    readAnswers(fields, {
      texts,
      absent: new Set(absent),
      compared: new Set(["auto_liability_limit"]),
      remarks: {
        fields: ["auto_liability_expiry_date", ...umbrella],
        changeNothing,
      },
    });

  // Without an answer, the question is open too, but it is no field.
  const open = read(null);
  expect(Object.keys(open.errors)).toEqual([
    "remarks",
    comparing("Auto liability"),
    ...umbrella,
  ]);
  expect(progressOf(open)).toBe(
    "1 question to answer, 1 to compare, 5 to fill in",
  );

  const yes = read(false);
  expect(Object.keys(yes.errors)).toEqual([
    comparing("Auto liability"),
    ...umbrella,
  ]);
  expect(yes.remarksChangeNothing).toBe(false);

  const no = read(true);
  expect(Object.keys(no.errors)).toEqual(["Umbrella"]);
  expect(no.compared).toEqual(["auto_liability_limit"]);
  expect(no.remarksChangeNothing).toBe(true);
  expect(read(true, ["Umbrella"]).errors).toEqual({});
});

test("a date looks the same everywhere and never breaks across lines", () => {
  // The spaces do not break.
  expect(formatDate("2026-02-28")).toBe("Feb\u00a028,\u00a02026");
  expect(
    withReadableDates(
      "Auto liability expired on 2026-02-28. Auto liability is $500,000, below the $1,000,000 minimum.",
    ),
  ).toBe(
    "Auto liability expired on Feb\u00a028,\u00a02026. Auto liability is $500,000, below the $1,000,000 minimum.",
  );
  // A name stays exactly as the certificate has it.
  const name =
    'The insured is "Since 2001-01-01 Example LLC", not "Other LLC".';
  expect(withReadableDates(name)).toBe(name);
});

test("an email about a sample is never offered for sending by an account", () => {
  const account = { demo_ends_at: null } as Organization;
  expect(deliveryOf(account, { sample: "expired" })).toBe("sample");
  expect(deliveryOf(account, { sample: null })).toBe("by_person");
  const demo = { demo_ends_at: "2026-12-29T00:00:00Z" } as Organization;
  expect(deliveryOf(demo, { sample: "expired" })).toBe("test_inbox");
});

test("the source of a letter in a column explains itself", () => {
  const field = (quote: string): ReviewedField => ({
    name: "additional_insured",
    status: "found",
    value: "yes",
    confirmed_value: null,
    evidence: { page: 1, quote, box: { left: 0, top: 0, right: 1, bottom: 1 } },
  });
  expect(sourceOf(field("y"))).toBe("Marked “Y” on page 1");
  expect(sourceOf(field("Additional insured: Yes"))).toBe(
    "Page 1: “Additional insured: Yes”",
  );
  expect(sourceOf({ ...field("y"), evidence: null })).toBeNull();
});

test("a finished review compares the confirmed dates with the day", async ({
  page,
}) => {
  await openEmail(page);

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
  // The same time as in the list above, and the exact one for whoever needs it.
  const time = details.locator("time").first();
  await expect(time).toHaveText(/^[A-Z][a-z]{2} \d+, \d+:\d{2}:\d{2}\s[AP]M$/);
  await expect(time).toHaveAttribute("title", /^\d{4}-\d{2}-\d{2} .* UTC$/);
});

/** Shows five pages in place of the sample's one. The fields stay the same. */
async function openLongCertificate(page: Page) {
  const maker = await page.context().newPage();
  await maker.setContent(
    "<div style='height: 9in; break-after: page'>Synthetic page</div>".repeat(
      4,
    ) + "<div>Synthetic page</div>",
  );
  const body = await maker.pdf({ format: "Letter" });
  await maker.close();
  await page.route("**/certificate", (route) =>
    route.fulfill({ contentType: "application/pdf", body }),
  );
  await openSample(page);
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
