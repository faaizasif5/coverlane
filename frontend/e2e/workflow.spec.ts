import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, type Page, test } from "@playwright/test";

import { breakCheck, openDemo, tryDemo, VENDOR } from "./demo";

const CERTIFICATES = path.join(import.meta.dirname, "../../backend/evals/data");
const COMPANY = "Sample General Contractors Inc.";
const EMAIL = process.env.E2E_EMAIL ?? "";
// General liability expired before this day on the first certificate, but not on the second.
const COVERAGE_DATE = "2027-01-15";

test("a new user has a certificate with an issue corrected", async ({
  page,
  context,
}) => {
  // It goes from the first sign-in to deleting the account, which is long for one test.
  test.slow();
  const firstLink = await openEmailedLink(page);
  await page.getByLabel("Company name").fill(COMPANY);
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByText("No vendors yet")).toBeVisible();
  // Trying again, as after a lost answer, leads on to the app.
  await page.goto("/welcome");
  await page.getByLabel("Company name").fill(COMPANY);
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByText("No vendors yet")).toBeVisible();
  await changeRequirements(page);
  await page.getByRole("link", { name: "Add vendor" }).click();
  await page.getByLabel("Company name").fill(VENDOR);
  await page.getByLabel("Contact email").fill("office@example.com");
  await page.getByRole("button", { name: "Add vendor" }).click();
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
  const vendorUrl = page.url();

  const hint = page.getByLabel("PDF file");
  await expect(hint).toHaveAccessibleDescription(/that you may share/);
  await expect(hint).toHaveAccessibleDescription(/outside AI service/);
  await expect(hint).not.toHaveAccessibleDescription(/real|made-up|demo/);
  await upload(page, "expired.pdf");
  await page.getByRole("link", { name: /^Coverage on/ }).click();

  await page.waitForURL("**/checks/*");
  // Stays open in its own tab and is never reloaded, so every step has to arrive live.
  const steps = await context.newPage();
  const stream = steps.waitForResponse(/\/run\/events$/);
  // The page would refresh itself without a stream, which must not hide that it is broken.
  let refreshes = 0;
  steps.on("request", (request) => {
    if (request.url().includes("/run?_rsc=")) refreshes += 1;
  });
  await steps.goto(`${page.url()}/run`);
  expect((await stream).status()).toBe(200);
  expect((await stream).headers()["content-type"]).toBe("text/event-stream");
  const now = steps.getByRole("status");
  await expect(now).toHaveText("A person confirms the fields");

  // Confirming is refused while a field is empty and nobody said that it is not stated.
  await insurerOf(page, "Auto liability").fill("");
  await confirmFields(page);
  await expect(
    page.getByText("1 thing needs your attention above."),
  ).toBeVisible();
  await expect(insurerOf(page, "Auto liability")).toBeFocused();
  await insurerOf(page, "Auto liability").fill("Placeholder Casualty Group");
  await confirmFields(page);
  await expect(
    page.getByRole("heading", { name: "1 issue found" }),
  ).toBeVisible();
  await expect(
    page.getByText("General liability expired on Feb 28, 2026.", {
      exact: true,
    }),
  ).toBeVisible();
  await expect(now).toHaveText("A person decides on the email");

  await page
    .getByRole("textbox", { name: "To", exact: true })
    .fill("renewals@example.com");
  await page
    .getByRole("textbox", { name: "Subject" })
    .fill("Please renew your certificate");
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Send it from your own email app" }),
  ).toBeVisible();
  await expect(page.getByText("test inbox")).toHaveCount(0);
  await expect(
    page.getByRole("link", { name: "Open in email app" }),
  ).toHaveAttribute(
    "href",
    /^mailto:renewals@example\.com\?subject=Please%20renew%20your%20certificate&body=.*Feb%2028%2C%202026/,
  );
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.getByRole("button", { name: "Copy text" }).click();
  await expect(page.getByText("Copied.")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain(
    "expired on Feb 28, 2026",
  );
  await expect(page.getByText("renewals@example.com")).toBeVisible();
  await expect(page.getByText("Please renew your certificate")).toBeVisible();
  for (const step of [
    "Email edited",
    "Email approved",
    "Email ready to send",
    "Check finished",
  ]) {
    await expect(steps.getByText(step, { exact: true })).toBeVisible();
  }
  expect(refreshes).toBe(0);

  await page.goto("/dashboard");
  await expect(group(page, "Issues found")).toContainText(VENDOR);

  await page.goto(vendorUrl);
  // With this comment, the test's worker is unsure of two values.
  await upload(page, "complete_table.pdf", "\n%unsure\n");
  await page.goto("/dashboard");
  // The known issue stays visible until a person has confirmed the new certificate.
  await expect(group(page, "Issues found")).toContainText(
    "New certificate:Ready to review",
  );

  await page.goto(vendorUrl);
  await page
    .getByRole("link", { name: /^Coverage on/ })
    .first()
    .click();
  await fillInsurers(page);
  await insurerOf(page, "Umbrella").fill("Placeholder Casualty Group");
  await settleUnsureValues(page);
  await confirmFields(page);
  await expect(
    page.getByRole("heading", { name: "No issues found, please review" }),
  ).toBeVisible();

  await page.goto(vendorUrl);
  await expect(page.getByText("1 fixed")).toBeVisible();
  await page.goto("/dashboard");
  await expect(group(page, "No issues found, please review")).toContainText(
    VENDOR,
  );
  await expect(group(page, "Issues found")).toHaveCount(0);

  await page.goto(vendorUrl);
  // With this comment, a remark could change two dates or be about an umbrella.
  await upload(page, "complete_table.pdf", "\n%remarked\n");
  await page
    .getByRole("link", { name: /^Coverage on/ })
    .first()
    .click();
  await fillInsurers(page);
  await answerForRemarks(page);
  await confirmFields(page);
  await expect(
    page.getByRole("heading", { name: "Confirmed fields" }),
  ).toBeVisible();
  await page.getByRole("link", { name: /^See each step/ }).click();
  await expect(page.getByText("Remarks set aside")).toBeVisible();

  await expectWayBackToTheApp(page);

  // The same way in leads a returning user to their own vendors.
  await signOut(page);
  await openEmailedLink(page, firstLink);
  await expect(page.getByRole("link", { name: VENDOR })).toBeVisible();

  await expectSampleIsNotSent(page, vendorUrl);
  await deleteVendor(page, vendorUrl);
  await deleteEverything(page);

  // A link works once.
  await page.goto(firstLink);
  await expect(page.getByText("expired or was already used")).toBeVisible();
});

test("a guest corrects a sample without an account", async ({ page }) => {
  await openDemo(page);
  await expect(page.getByText("Deleted after 24 hours.")).toBeVisible();
  await expect(page.getByLabel("PDF file")).toHaveCount(0);
  const vendorUrl = page.url();

  await checkSample(page, "Expired policy");
  await insurerOf(page, "Auto liability").fill("Placeholder Casualty Group");
  await confirmFields(page);
  await expect(page.getByText("we saved it")).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Text" })).toHaveValue(
    /expired on Feb 28, 2026/,
  );
  await page.getByRole("button", { name: "Approve and send" }).click();
  await expect(
    page.getByRole("heading", { name: "Email sent to the test inbox" }),
  ).toBeVisible();

  // The list says what is wrong, and that it was a sample.
  await page.goto("/vendors?status=issues_found");
  const row = page.getByRole("row").filter({ hasText: VENDOR });
  await expect(row).toContainText("General liability expired on");
  await expect(row).toContainText("Issues found");
  await expect(row).toContainText("Finished");
  await expect(row).toContainText("Sample.");
  await page.getByRole("button", { name: /^Not checked yet/ }).click();
  await expect(page.getByText("No vendors match")).toBeVisible();

  await page.goto(vendorUrl);
  await checkSample(page, "Corrected certificate");
  await confirmFields(page);
  await expect(
    page.getByRole("heading", { name: "No issues found, please review" }),
  ).toBeVisible();
  await page.goto(vendorUrl);
  await expect(page.getByText("1 fixed")).toBeVisible();
  await page.goto("/vendors");
  await expect(row).toContainText("No issues found, please review");
  // Never without "please review", which would read like an approval.
  await expect(row).not.toContainText(/no issues found(?!, please review)/i);

  // Coming back leads to the same demo.
  await page.goto("/");
  await tryDemo(page);
  await expect(page.getByRole("link", { name: VENDOR })).toBeVisible();
});

test("a guest breaks two checks and watches them recover", async ({ page }) => {
  await page.goto("/");
  await tryDemo(page);
  await checkSample(page, "Expired policy");
  await page.getByRole("link", { name: "See each step, or break it" }).click();

  await breakCheck(page, "The worker crashes");
  await expect(page.getByText("as if it had crashed")).toBeVisible();
  await expect(page.getByText("Continued where it stopped")).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "It recovered" }),
  ).toBeVisible();
  await expect(page.getByText("Certificate read", { exact: true })).toHaveCount(
    1,
  );

  await breakCheck(page, "The email is sent, but the answer is lost");
  // The steps of the check before it are gone.
  await expect(page.getByText("as if it had crashed")).toHaveCount(0);
  await page.getByRole("link", { name: "Confirm the fields" }).click();
  await insurerOf(page, "Auto liability").fill("Placeholder Casualty Group");
  await confirmFields(page);
  await page.getByRole("link", { name: "Decide on the email" }).click();
  await page.getByRole("button", { name: "Approve and send" }).click();
  await expect(page.getByText("but the answer was lost")).toBeVisible();
  await expect(page.getByText("in the test inbox: 1")).toBeVisible();
  await expect(page.getByText("Check finished")).toBeVisible();
});

test("a forged return link signs nobody in and leads nowhere else", async ({
  page,
}) => {
  for (const query of [
    "code=forged&next=https://example.com",
    "next=https://example.com",
    "error=access_denied&error_code=otp_expired",
  ]) {
    await page.goto(`/auth/callback?${query}`);
    await expect(page).toHaveURL(/^http:\/\/localhost:3100\/sign-in\?reason=/);
    await page.goto("/dashboard");
    await expect(page).toHaveURL(/\/sign-in$/);
  }
});

/** Someone with an account is never asked to sign in again, or sent to a demo that is not one. */
async function expectWayBackToTheApp(page: Page) {
  for (const path of [
    "/",
    "/demo-ended",
    "/privacy",
    "/terms",
    "/sign-in",
    "/sign-in?reason=old_link",
  ]) {
    await page.goto(path);
    const wayBack = page.getByRole("link", { name: "Open the app" }).first();
    await expect(wayBack, path).toHaveAttribute("href", "/dashboard");
    await expect(page.getByRole("link", { name: "Sign in" })).toHaveCount(0);
    await expect(
      page.getByRole("button", { name: /demo|Email me a link/ }),
    ).toHaveCount(0);
  }

  // The API can refuse a session that looks fine to the page. The demo would use the same one.
  await page.goto("/sign-in?reason=refused");
  await expect(page.getByLabel("Email")).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  await expect(page.getByRole("button", { name: /demo/ })).toHaveCount(0);

  await page.goto("/");
  await page.getByRole("link", { name: "Open the app" }).first().click();
  await expect(page.getByRole("link", { name: VENDOR })).toBeVisible();
}

/** The public pages know at once that nobody is signed in any more. */
async function signOut(page: Page) {
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByLabel("Email")).toBeVisible();
  await page.getByRole("link", { name: "Coverlane" }).click();
  await expect(page.getByRole("link", { name: "Sign in" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Open the app" })).toHaveCount(0);
}

/** The vendor is real, so nobody should get an email about a certificate that is made up. */
async function expectSampleIsNotSent(page: Page, vendorUrl: string) {
  await page.goto(vendorUrl);
  await checkSample(page, "Expired policy");
  // Only the demo offers to break it.
  await expect(
    page.getByRole("link", { name: "See each step", exact: true }),
  ).toBeVisible();
  await insurerOf(page, "Auto liability").fill("Placeholder Casualty Group");
  await confirmFields(page);
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(
    page.getByRole("heading", {
      name: "Email approved, not sent because this was a sample",
    }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: /email app/ })).toHaveCount(0);
}

async function deleteVendor(page: Page, vendorUrl: string) {
  const start = page.getByRole("button", { name: "Delete vendor" });
  const dialog = page.getByRole("alertdialog");
  await page.goto(`${vendorUrl}/edit`);
  await start.click();
  await expect(dialog).toContainText("cannot be undone");
  await dialog.getByRole("button", { name: "Keep it" }).click();
  await expect(start).toBeFocused();
  await start.click();
  await dialog.getByRole("button", { name: "Delete vendor" }).click();
  await expect(page).toHaveURL(/\/vendors$/);
  await expect(page.getByText("No vendors yet")).toBeVisible();

  await page.goto(vendorUrl);
  await expect(page.getByText("This page does not exist")).toBeVisible();
}

async function deleteEverything(page: Page) {
  await page.goto("/settings");
  const typed = page.getByLabel(/^Type your company name/);
  const start = page.getByRole("button", { name: "Delete everything" });
  const dialog = page.getByRole("alertdialog");
  await typed.fill("Another company");
  await start.click();
  await expect(typed).toBeFocused();
  await expect(page.getByText(`Type “${COMPANY}” exactly.`)).toBeVisible();
  await expect(dialog).toHaveCount(0);

  await typed.fill(COMPANY);
  await start.click();
  await dialog.getByRole("button", { name: "Delete everything" }).click();
  await expect(
    page.getByText("Your account and data were deleted."),
  ).toBeVisible();
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/sign-in$/);
}

/** Leaves them as they were, because the recorded replies depend on them. */
async function changeRequirements(page: Page) {
  const limit = page.getByLabel("Auto liability limit");
  await page.getByRole("link", { name: "Settings" }).click();
  await saveLimit("2000000");

  await page.getByRole("link", { name: "Coverlane" }).click();
  await expect(page.getByText("No vendors yet")).toBeVisible();
  await page.goBack();
  await expect(limit).toHaveValue("$2,000,000");

  await saveLimit("1000000");
  await page.getByRole("link", { name: "Coverlane" }).click();

  async function saveLimit(dollars: string) {
    await limit.fill(dollars);
    await page.getByRole("button", { name: "Save requirements" }).click();
    await expect(page.getByText("Saved. New checks")).toBeVisible();
  }
}

/** Asks for a link and opens it, which is how people sign up and sign in. */
async function openEmailedLink(page: Page, previous?: string) {
  await page.goto("/sign-in");
  await page.getByLabel("Email").fill(EMAIL);
  await page.getByRole("button", { name: "Email me a link" }).click();
  await expect(
    page.getByRole("heading", { name: "Check your email" }),
  ).toBeVisible();
  const link = await newestLink(page, previous);
  await page.goto(link);
  return link;
}

/** Reads the email in Mailpit, which catches everything local Supabase sends. */
async function newestLink(page: Page, previous?: string): Promise<string> {
  const url = `${process.env.E2E_MAIL_URL}/view/latest.txt?query=to:${EMAIL}`;
  let link: string | undefined;
  await expect(async () => {
    const email = await (await page.request.get(url)).text();
    link = /https?:\/\/[^\s)]+\/verify\?[^\s)]+/.exec(email)?.[0];
    expect(link).toBeDefined();
    expect(link).not.toBe(previous);
  }).toPass();
  return link ?? "";
}

async function upload(page: Page, certificate: string, comment = "") {
  const file = readFileSync(`${CERTIFICATES}/${certificate}`);
  await page.getByLabel("PDF file").setInputFiles({
    name: certificate,
    mimeType: "application/pdf",
    buffer: Buffer.concat([file, Buffer.from(comment)]),
  });
  await page.getByLabel("Check coverage on").fill(COVERAGE_DATE);
  await page.getByRole("button", { name: "Upload and check" }).click();
  await expect(page.getByText("Ready to review").first()).toBeVisible();
}

/** A value that nothing confirms needs a tick or a correction, also on a phone. */
async function settleUnsureValues(page: Page) {
  const desktop = page.viewportSize();
  const auto = page.getByRole("group", { name: "Auto liability" });
  const umbrella = page.getByRole("group", { name: "Umbrella" });
  const progress = page.getByRole("region", { name: "Progress" });
  await expect(page.getByText("Please check", { exact: true })).toHaveCount(2);
  await expect(progress).toContainText("2 need you");

  await confirmFields(page);
  await expect(
    page.getByText("2 things need your attention above."),
  ).toBeVisible();
  const autoTick = auto.getByLabel(/^I compared it with the certificate/);
  await expect(autoTick).toBeFocused();
  await auto.getByLabel("Policy number", { exact: true }).fill("Corrected 1");
  await expect(autoTick).toHaveCount(0);
  await expect(progress).toContainText("1 needs you");

  await page.setViewportSize({ width: 375, height: 812 });
  await progress.getByRole("button", { name: "Go to the next one" }).click();
  const tick = umbrella.getByLabel(/^I compared it with the certificate/);
  await expect(tick).toBeFocused();
  await page.keyboard.press("Space");
  await expect(umbrella.getByText("Compared by you")).toBeVisible();
  await expect(page.getByText("Please check", { exact: true })).toHaveCount(0);
  await expect(progress).not.toContainText("need");
  if (desktop) await page.setViewportSize(desktop);
}

async function fillInsurers(page: Page) {
  for (const [policy, insurer] of [
    ["General liability", "Example Mutual Insurance Co."],
    ["Auto liability", "Placeholder Casualty Group"],
    ["Workers’ compensation", "Example Mutual Insurance Co."],
  ] as const) {
    await insurerOf(page, policy).fill(insurer);
  }
}

/** One answer about a remark settles what waits only for it, and can be taken back. */
async function answerForRemarks(page: Page) {
  const question = page.getByRole("radiogroup", { name: /^Does this text/ });
  const no = question.getByLabel("No, it is about something else");
  const yes = question.getByLabel("Yes, or I’m not sure");
  const auto = page.getByRole("group", { name: "Auto liability" });
  const umbrella = page.getByRole("group", { name: "Umbrella" });
  const progress = page.getByRole("region", { name: "Progress" });
  const toCheck = page.getByText("Please check", { exact: true });
  // A screen reader says the text too, because the focus can go right to the answers.
  await expect(question).toHaveAccessibleDescription(/Event on 10\/03\/2026/);
  await expect(toCheck).toHaveCount(2);
  await expect(progress).toContainText("17 of 24 filled in, 8 need you");

  await confirmFields(page);
  await expect(question.getByText("then choose an answer")).toBeVisible();
  await expect(no).toBeFocused();
  await expect(page.locator("[data-evidence]")).toHaveCount(1);
  await page.keyboard.press("Space");
  await expect(toCheck).toHaveCount(0);
  await expect(progress).toContainText("19 of 24 filled in, 5 need you");
  const none = umbrella.getByLabel("The certificate has no umbrella policy");
  await none.check();
  await auto.getByLabel("Expiry date", { exact: true }).fill("2027-08-01");
  await expect(progress).not.toContainText("need");

  await page.keyboard.press("Shift+Tab");
  await yes.check();
  await expect(toCheck).toHaveCount(1);
  await expect(auto.getByText("Changed by you")).toBeVisible();
  await expect(umbrella.getByText("Unclear")).toHaveCount(5);
  await expect(none).toHaveCount(0);

  await no.check();
  await expect(none).toBeChecked();
  await expect(progress).toContainText("19 of 24 filled in, 5 not on the");
  await expect(progress).not.toContainText("need");
}

async function checkSample(page: Page, name: string) {
  await page
    .getByRole("listitem")
    .filter({ has: page.getByRole("heading", { name }) })
    .getByRole("button")
    .click();
  await page.waitForURL("**/checks/*");
  await expect(page.getByText("Sample. The AI’s replies")).toBeVisible();
}

async function confirmFields(page: Page) {
  // The certificate is drawn next to its fields.
  await expect(page.locator("canvas").first()).toBeVisible();
  await page.getByRole("button", { name: "Confirm fields" }).click();
}

function insurerOf(page: Page, policy: string) {
  return page
    .getByRole("group", { name: policy })
    .getByLabel("Insurer", { exact: true });
}

function group(page: Page, title: string) {
  return page.getByRole("region", { name: new RegExp(`^${title} \\(`) });
}
