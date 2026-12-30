import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";

import { type Dialog, expect, type Page, test } from "@playwright/test";

import {
  askToReload,
  breakCheck,
  openDemo,
  openFromMenu,
  settled,
  tryDemo,
  VENDOR,
} from "./demo";

const CERTIFICATES = path.join(import.meta.dirname, "../../backend/evals/data");
const COMPANY = "Sample General Contractors Inc.";
const EMAIL = process.env.E2E_EMAIL ?? "";
const PHONE = { width: 375, height: 812 };
// General liability expired before this day on the first certificate, but not on the second.
const COVERAGE_DATE = "01/15/2027";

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
  // Without live steps, nothing but the upload itself can have updated the page before.
  await page.route("**/run/events", (route) => route.fulfill({ status: 503 }));
  const left = page.getByText("10 of 10 uploads left today");
  await expect(left).toBeVisible();
  await expect(hint).toHaveAccessibleDescription(/10 uploads left today/);
  const area = await hint.boundingBox();
  expect((await left.boundingBox())?.y).toBeGreaterThanOrEqual(
    (area?.y ?? Infinity) + (area?.height ?? 0),
  );
  await startUpload(page, "expired.pdf");
  await page.goBack();
  await expect(page.getByRole("link", { name: /^Coverage on/ })).toBeVisible();
  await expect(page.getByText("9 of 10 uploads left today")).toBeVisible();
  await page.goForward();
  await expect(
    page.getByRole("button", { name: "Confirm fields" }),
  ).toBeVisible();
  await page.unroute("**/run/events");
  const stages = page.getByRole("list", { name: "Stages of this check" });
  await expect(stages.locator("[aria-current=step]")).toContainText(
    "You confirm",
  );
  await expect(stages).toContainText(/\d+ of 24 fields read clearly/);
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
  // The check is over. Whether they use the email is up to them.
  await expect(page.getByText("Finished", { exact: true })).toBeVisible();
  await expect(stages).toContainText("1 issue found");
  await expect(
    page.getByRole("heading", { name: "Email you can send" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: /Approve|Reject/ }),
  ).toHaveCount(0);
  await expect(page.getByText(/test inbox|approve/i)).toHaveCount(0);

  await page
    .getByRole("textbox", { name: "To", exact: true })
    .fill("renewals@example.com");
  await page
    .getByRole("textbox", { name: "Subject" })
    .fill("Please renew your certificate");
  const text = page.getByRole("textbox", { name: "Text" });
  await text.fill(`${await text.inputValue()}Added by hand.`);
  await expect(
    page.getByRole("link", { name: "Open in email app" }),
  ).toHaveAttribute(
    "href",
    /^mailto:renewals@example\.com\?subject=Please%20renew%20your%20certificate&body=.*Feb%2028%2C%202026.*Added%20by%20hand\.$/,
  );
  await openFromMenu(page, "Vendors");
  await page.goBack();
  const subject = page.getByRole("textbox", { name: "Subject" });
  await expect(subject).toHaveValue("Please renew your certificate");
  const questions: string[] = [];
  const stay = async (dialog: Dialog) => {
    questions.push(dialog.type());
    await dialog.dismiss();
  };
  page.on("dialog", stay);
  await askToReload(page);
  await expect.poll(() => questions).toEqual(["beforeunload"]);
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.getByRole("button", { name: "Copy text" }).click();
  await expect(page.getByText("Copied.")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toMatch(
    /expired on Feb 28, 2026[^]*Added by hand\.$/,
  );
  // The changes are elsewhere now, so nothing is lost.
  await page.reload();
  expect(questions).toEqual(["beforeunload"]);
  page.off("dialog", stay);
  for (const step of ["Email written", "Check finished"]) {
    await expect(steps.getByText(step, { exact: true })).toBeVisible();
  }
  await expect(steps.getByText("A person decides on the email")).toHaveCount(0);
  expect(refreshes).toBe(0);
  const firstCheck = page.url();

  await page.goto("/dashboard");
  await expect(group(page, "Issues found")).toContainText(VENDOR);

  await page.goto(vendorUrl);
  // With this comment, the test's worker is unsure of five values in three sections.
  await upload(page, "complete_table.pdf", "\n%unsure\n");
  const secondCheck = page.url();
  await page.goto("/dashboard");
  // The known issue stays visible until a person has confirmed the new certificate.
  await expect(group(page, "Issues found")).toContainText(
    "New certificate:Ready to review",
  );

  await page.goto(secondCheck);
  await expect(page.getByText("read without its picture")).toHaveCount(0);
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
  // The worker also says that it could not use the picture.
  await upload(page, "complete_table.pdf", "\n%remarked\n");
  await expect(
    page.getByText("This certificate was read without its picture"),
  ).toBeVisible();
  await expect(
    page.getByLabel("Not on the certificate: Policy number"),
  ).toHaveAccessibleDescription(/may have missed it/);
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

  await expectOnlyCertificatesAreTaken(page, vendorUrl);
  await expectOldSampleIsNotSent(page, firstCheck);
  await expectOldCheckCanBeDecided(page, vendorUrl);
  await expectLimitIsShown(page, vendorUrl, secondCheck);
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
async function expectOldSampleIsNotSent(page: Page, checkUrl: string) {
  await page.goto(checkUrl);
  const send = page.getByRole("link", { name: "Open in email app" });
  await expect(send).toBeVisible();
  changeCheck("sample", checkUrl);
  await page.reload();
  await expect(
    page.getByRole("heading", {
      name: "Email about a sample, not for sending",
    }),
  ).toBeVisible();
  await expect(send).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Copy text" })).toHaveCount(0);
  // Only the demo offers to break it.
  await expect(
    page.getByRole("link", { name: "See each step", exact: true }),
  ).toBeVisible();

  changeCheck("waiting", checkUrl);
  await page.reload();
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(
    page.getByRole("heading", {
      name: "Email approved, not sent because this was a sample",
    }),
  ).toBeVisible();
  await expect(send).toHaveCount(0);
}

/** Such checks waited for a decision when this was still a step of theirs. */
async function expectOldCheckCanBeDecided(page: Page, vendorUrl: string) {
  await page.goto(vendorUrl);
  await upload(page, "expired.pdf");
  await insurerOf(page, "Auto liability").fill("Placeholder Casualty Group");
  await confirmFields(page);
  await expect(page.getByText("Finished", { exact: true })).toBeVisible();
  changeCheck("waiting", page.url());
  await page.reload();
  await page.getByRole("button", { name: "Approve", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Send it from your own email app" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Open in email app" }),
  ).toBeVisible();
}

function changeCheck(
  command: "sample" | "waiting" | "used-up",
  checkUrl: string,
) {
  execFileSync(
    "uv",
    [
      "run",
      "python",
      "tests/integration/e2e_stack.py",
      command,
      path.basename(checkUrl),
    ],
    {
      cwd: path.join(import.meta.dirname, "../../backend"),
      env: {
        ...process.env,
        SUPABASE_SECRET_KEY: process.env.E2E_STORAGE_KEY,
      },
    },
  );
}

/** Also on a page that was open while the last uploads were used elsewhere. */
async function expectLimitIsShown(
  page: Page,
  vendorUrl: string,
  checkUrl: string,
) {
  await page.goto(vendorUrl);
  await expect(page.getByText(/^\d of 10 uploads left today$/)).toBeVisible();
  changeCheck("used-up", checkUrl);
  await page
    .getByLabel("PDF file")
    .setInputFiles(`${CERTIFICATES}/complete_table.pdf`);
  await page.getByRole("button", { name: "Upload and check" }).click();
  await expect(
    page.getByText(
      /all of today’s uploads \(10\)\. You can upload again from [A-Z][a-z]{2} \d+, \d+:\d{2}/,
    ),
  ).toBeVisible();
  await expect(
    page.getByText("today’s uploads. You can upload again tomorrow."),
  ).toBeVisible();
}

/** What cannot be read is said before it uses up one of the day's uploads, if the browser knows. */
async function expectOnlyCertificatesAreTaken(page: Page, vendorUrl: string) {
  await page.goto(vendorUrl);
  await expect(
    page.getByRole("heading", { name: "Upload a certificate" }),
  ).toBeVisible();
  await expect(page.getByText("Check a sample")).toHaveCount(0);

  const checks = page.getByRole("region", { name: "Checks" });
  const before = await checks.getByRole("link", { name: /^Coverage/ }).count();
  const send = page.getByRole("button", { name: "Upload and check" });
  const problem = page.getByRole("alert").filter({ hasText: /./ });
  const picture = page.getByRole("img", { name: "First page of" });
  await choose(page, "six-pages.pdf", pdfOf(Array(6).fill("Certificate")));
  await expect(page.getByText("6 pages", { exact: true })).toBeVisible();
  await expect(problem).toContainText("has 6 pages");
  await send.click();
  await choose(page, "locked.pdf", pdfOf(["Certificate"], { locked: true }));
  await expect(problem).toContainText("password");
  await expect(picture).toHaveCount(0);
  await send.click();
  await choose(page, "large.pdf", Buffer.alloc(4 * 1024 * 1024 + 1));
  await expect(problem).toContainText("larger than 4 MB");
  await send.click();
  // Sent before the browser has looked at it.
  const looker = /pdf\.worker/;
  await page.reload();
  await page.route(looker, async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await route.continue();
  });
  await choose(page, "six-pages.pdf", pdfOf(Array(6).fill("Certificate")));
  await send.click();
  await expect(page.getByRole("button", { name: "Uploading…" })).toBeVisible();
  await expect(problem).toContainText("has 6 pages");
  await page.unroute(looker);
  // None of them became a check.
  await expect(send).toBeEnabled();
  await page.reload();
  await expect(checks.getByRole("link", { name: /^Coverage/ })).toHaveCount(
    before,
  );

  // The browser cannot draw it, but only the API may judge that.
  await choose(page, "damaged.pdf", Buffer.from("%PDF-1.7 damaged"));
  await expect(page.locator(".react-pdf__message--error")).toBeAttached();
  await expect(problem).toHaveCount(0);
  await expect(picture).toHaveCount(0);

  await choose(page, "invoice.pdf", pdfOf(["INVOICE 20931, total due $950"]));
  await expect(picture).toBeVisible();
  await expect(page.getByText("1 page", { exact: true })).toBeVisible();
  const top = async (part: typeof picture) =>
    (await part.boundingBox())?.y ?? 0;
  expect(await top(picture)).toBeLessThan(
    await top(page.getByLabel("PDF file")),
  );
  await send.click();
  await page.waitForURL("**/checks/*");
  await expect(
    page.getByText("does not look like a certificate of liability insurance"),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Try again" })).toHaveCount(0);
}

async function choose(page: Page, name: string, buffer: Buffer) {
  await page
    .getByLabel("PDF file")
    .setInputFiles({ name, mimeType: "application/pdf", buffer });
}

/** A PDF with a line of text on each page. */
function pdfOf(texts: string[], { locked = false } = {}): Buffer {
  const kids = texts.map((_, index) => `${4 + index * 2} 0 R`).join(" ");
  const objects = [
    "<</Type/Catalog/Pages 2 0 R>>",
    `<</Type/Pages/Kids[${kids}]/Count ${texts.length}>>`,
    "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ...texts.flatMap((text, index) => {
      const content = `BT /F1 14 Tf 60 700 Td (${text}) Tj ET`;
      return [
        `<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 3 0 R>>>>/Contents ${5 + index * 2} 0 R>>`,
        `<</Length ${content.length}>>stream\n${content}\nendstream`,
      ];
    }),
  ];
  let file = "%PDF-1.4\n";
  const starts = objects.map((object, index) => {
    const start = file.length;
    file += `${index + 1} 0 obj\n${object}\nendobj\n`;
    return `${String(start).padStart(10, "0")} 00000 n \n`;
  });
  const size = objects.length + 1;
  // Keys that no password fits.
  const key = "ab".repeat(32);
  const lock = `/ID[<${key}><${key}>]/Encrypt<</Filter/Standard/V 1/R 2/O<${key}>/U<${key}>/P -4>>`;
  const end = file.length;
  return Buffer.from(
    `${file}xref\n0 ${size}\n0000000000 65535 f \n${starts.join("")}` +
      `trailer<</Size ${size}/Root 1 0 R${locked ? lock : ""}>>\nstartxref\n${end}\n%%EOF`,
  );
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
  await startUpload(page, certificate, comment);
  // The form opens by itself once the certificate was read.
  await expect(
    page.getByRole("button", { name: "Confirm fields" }),
  ).toBeVisible();
}

async function startUpload(page: Page, certificate: string, comment = "") {
  const file = readFileSync(`${CERTIFICATES}/${certificate}`);
  await page.getByLabel("PDF file").setInputFiles({
    name: certificate,
    mimeType: "application/pdf",
    buffer: Buffer.concat([file, Buffer.from(comment)]),
  });
  const day = page.getByLabel("Check coverage on");
  await expect(day).toHaveValue(/^\d{2}\/\d{2}\/\d{4}$/);
  await day.fill("13/45/2026");
  await page.getByRole("button", { name: "Upload and check" }).click();
  await expect(page.getByText("Enter a date between 2000")).toBeVisible();
  await expect(day).toBeFocused();
  await day.fill(COVERAGE_DATE);
  await page.getByRole("button", { name: "Upload and check" }).click();
  await page.waitForURL("**/checks/*");
}

/** One answer for each section with a value that nothing confirms, also on a phone. */
async function settleUnsureValues(page: Page) {
  const desktop = page.viewportSize();
  const auto = page.getByRole("group", { name: "Auto liability" });
  const umbrella = page.getByRole("group", { name: "Umbrella" });
  const progress = page.getByRole("region", { name: "Progress" });
  const toCheck = page.getByText("Please check", { exact: true });
  const match = { name: /^These match the certificate/ };
  await expect(toCheck).toHaveCount(5);
  await expect(progress).toContainText("5 to compare");
  await expect(progress).toContainText("3 of 6 sections ready");
  // Sections without a doubt need nothing.
  await expect(page.getByRole("button", match)).toHaveCount(3);

  // A large screen has the whole certificate beside the fields.
  const small = page.getByRole("region", { name: / on the certificate/ });
  await expect(small).toHaveCount(0);
  await expect(auto).toContainText("Find it in the document");

  // The app knows where the umbrella policy is, but not the number of the auto policy.
  await page.setViewportSize(PHONE);
  const part = umbrella.getByRole("region", {
    name: "Umbrella on the certificate",
  });
  await part.scrollIntoViewIfNeeded();
  await expect(part.locator("canvas")).toBeVisible();
  await expect(part.locator("[data-mark]").first()).toBeInViewport();
  await expect(auto).toContainText("does not know the exact place");
  await expect(
    page.getByRole("region", { name: "Other terms on the certificate" }),
  ).toHaveCount(0);

  // Both names are in view, although one is at the top of the page and the other at the bottom.
  const names = page.getByRole("group", { name: "Names" });
  await names.scrollIntoViewIfNeeded();
  const nameMarks = names.locator("[data-mark]");
  await expect(nameMarks).toHaveCount(2);
  for (const mark of await nameMarks.all()) await expect(mark).toBeInViewport();
  await names.getByRole("button", match).click();
  await expect(names.getByText("Compared by you")).toHaveCount(2);

  // Scrolled away by accident, it comes back with the field.
  const view = umbrella.getByRole("region", {
    name: "Umbrella on the certificate",
  });
  await view.evaluate((element) => element.scrollTo(0, 0));
  await expect(view.locator("[data-mark]").first()).not.toBeInViewport();
  await umbrella.getByLabel("Limit ($)", { exact: true }).focus();
  await view.scrollIntoViewIfNeeded();
  await expect(view.locator("[data-mark]").first()).toBeInViewport();
  // A place that only the person found stays in view while they type what it says.
  const found = auto.getByRole("region", {
    name: "Auto liability on the certificate",
  });
  await found.scrollIntoViewIfNeeded();
  await expect(found.locator("canvas")).toBeVisible();
  await found.evaluate((element) => element.scrollTo(0, element.scrollHeight));
  const place = await found.evaluate((element) => element.scrollTop);
  expect(place).toBeGreaterThan(0);
  await auto.getByLabel("Policy number", { exact: true }).focus();
  await settled(page);
  expect(await found.evaluate((element) => element.scrollTop)).toBe(place);
  if (desktop) await page.setViewportSize(desktop);

  await confirmFields(page);
  await expect(
    page.getByText("2 things need your attention above."),
  ).toBeVisible();
  await expect(auto.getByRole("button", match)).toBeFocused();
  await auto.getByLabel("Policy number", { exact: true }).fill("Corrected 1");
  await expect(auto.getByRole("button", match)).toHaveCount(0);
  await expect(progress).toContainText("2 to compare");

  await page.setViewportSize(PHONE);
  await progress.getByRole("button", { name: "Go to the next one" }).click();
  const both = umbrella.getByRole("button", match);
  await expect(both).toBeFocused();
  await page.keyboard.press("Space");
  await expect(both).toHaveAttribute("aria-pressed", "true");
  await expect(umbrella.getByText("Compared by you")).toHaveCount(2);
  await expect(toCheck).toHaveCount(0);
  await expect(progress).not.toContainText("to compare");
  // It can be taken back.
  await page.keyboard.press("Space");
  await expect(toCheck).toHaveCount(2);
  // An answer that was taken back does not return with the value.
  const number = umbrella.getByLabel("Policy number", { exact: true });
  const original = await number.inputValue();
  await both.click();
  await number.fill("Changed 1");
  await number.fill(original);
  await expect(toCheck).toHaveCount(1);
  await number.fill("Changed 1");
  await both.click();
  await expect(both).toHaveAttribute("aria-pressed", "false");
  await number.fill(original);
  await expect(toCheck).toHaveCount(2);
  await both.click();
  await expect(progress).toContainText("24 of 24 filled in");
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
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
  await expect(progress).toContainText(
    "1 question to answer, 2 to compare, 5 to fill in",
  );

  await confirmFields(page);
  await expect(question.getByText("then choose an answer")).toBeVisible();
  await expect(no).toBeFocused();
  await expect(page.locator("[data-evidence]")).toHaveCount(1);
  await page.keyboard.press("Space");
  await expect(toCheck).toHaveCount(0);
  await expect(progress).toContainText("5 to fill in");
  const none = umbrella.getByLabel("The certificate has no umbrella policy");
  await expect(none).toHaveAccessibleDescription(/may have missed it/);
  await none.check();
  await auto.getByLabel("Expiry date", { exact: true }).fill("2027-08-01");
  await expect(progress).not.toContainText(/to (answer|compare|fill in)/);

  await page.keyboard.press("Shift+Tab");
  await yes.check();
  await expect(toCheck).toHaveCount(1);
  await expect(auto.getByText("Changed by you")).toBeVisible();
  await expect(umbrella.getByText("Unclear")).toHaveCount(5);
  await expect(none).toHaveCount(0);

  await no.check();
  await expect(none).toBeChecked();
  await expect(progress).toContainText("19 of 24 filled in, 5 not on the");
  await expect(progress).not.toContainText(/to (answer|compare|fill in)/);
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
