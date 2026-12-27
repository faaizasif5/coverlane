import { expect, type Page, test } from "@playwright/test";

import {
  breakCheck,
  openDemo,
  openEmail,
  openFromMenu,
  openSample,
  tryDemo,
} from "./demo";

test("typed values wait while the person looks at another page", async ({
  page,
}) => {
  await openSample(page);
  const insured = page.getByLabel("Insured", { exact: true });
  const holder = page.getByLabel("Certificate holder", { exact: true });
  const isNotStated = page.getByLabel(
    "Not on the certificate: Certificate holder",
  );
  await insured.fill("Typed by a person");
  await holder.fill("");
  await isNotStated.check();

  await openFromMenu(page, "Overview");
  await page.goBack();
  await expect(insured).toHaveValue("Typed by a person");
  await expect(isNotStated).toBeChecked();
});

test("a changed email waits while the person looks at another page", async ({
  page,
}) => {
  await openEmail(page);
  const subject = page.getByRole("textbox", { name: "Subject" });
  await subject.fill("Changed by a person");

  await page.getByRole("link", { name: "See each step, or break it" }).click();
  await expect(page.getByRole("heading", { name: "Steps" })).toBeVisible();
  await page
    .getByRole("navigation", { name: "Breadcrumb" })
    .getByRole("link", { name: /^Coverage on/ })
    .click();
  await expect(subject).toHaveValue("Changed by a person");
});

test("the browser asks before typed values are lost, but not after sending them", async ({
  page,
}) => {
  await openSample(page);
  const questions: string[] = [];
  page.on("dialog", async (dialog) => {
    questions.push(dialog.type());
    await dialog.dismiss();
  });
  const insured = page.getByLabel("Insured", { exact: true });
  const insurer = page
    .getByRole("group", { name: "Auto liability" })
    .getByLabel("Insurer", { exact: true });

  // A click, because a browser never asks someone who only looked.
  await insured.click();
  await page.reload();
  expect(questions).toEqual([]);
  await expect(
    page.getByRole("button", { name: "Confirm fields" }),
  ).toBeEnabled();

  await insurer.fill("Another Example Insurer");
  await openFromMenu(page, "Vendors");
  await askToReload(page);
  await expect.poll(() => questions).toEqual(["beforeunload"]);
  await page.goBack();
  await expect(insurer).toHaveValue("Another Example Insurer");

  await page.getByRole("button", { name: "Confirm fields" }).click();
  const approve = page.getByRole("button", { name: "Approve and send" });
  await expect(approve).toBeEnabled();
  // The form is gone, and the next Tab goes to what took its place.
  await expect(page.locator("#work")).toBeFocused();
  await page.reload();
  expect(questions).toEqual(["beforeunload"]);

  await expect(approve).toBeEnabled();
  await page.getByRole("textbox", { name: "Subject" }).fill("Changed");
  await approve.click();
  await expect(
    page.getByRole("heading", { name: "Email sent to the test inbox" }),
  ).toBeVisible();
  await page.reload();
  expect(questions).toEqual(["beforeunload"]);
});

test("the browser asks nothing once somebody else has confirmed the fields", async ({
  page,
}) => {
  await openSample(page);
  let questions = 0;
  page.on("dialog", async (dialog) => {
    questions += 1;
    await dialog.dismiss();
  });
  await page.getByLabel("Insured", { exact: true }).fill("Typed by a person");

  const other = await page.context().newPage();
  await other.goto(page.url());
  await other.getByRole("button", { name: "Confirm fields" }).click();
  const approve = { name: "Approve and send" };
  await expect(other.getByRole("button", approve)).toBeEnabled();

  await page.getByRole("button", { name: "Confirm fields" }).click();
  await expect(page.getByRole("button", approve)).toBeEnabled();
  await page.reload();
  expect(questions).toBe(0);
});

test("what the API refused still waits, also in a check that was broken on purpose", async ({
  page,
}) => {
  await openSample(page);
  await page.getByRole("link", { name: "See each step, or break it" }).click();
  await breakCheck(page, "The email is sent, but the answer is lost");
  await page.getByRole("link", { name: "Confirm the fields" }).click();
  const expiry = page
    .getByRole("group", { name: "Auto liability" })
    .getByLabel("Expiry date", { exact: true });
  const confirm = page.getByRole("button", { name: "Confirm fields" });
  await expect(confirm).toBeEnabled();
  const before = await expiry.inputValue();
  // A browser accepts this year, but the API does not.
  await expiry.fill("20270-01-01");
  await confirm.click();
  await expect(page.getByText("Some values are not valid")).toBeVisible();
  await openFromMenu(page, "Vendors");
  await page.goBack();
  await expect(expiry).toHaveValue("20270-01-01");

  await expiry.fill(before);
  await confirm.click();
  await page.getByRole("link", { name: "Decide on the email" }).click();
  const recipient = page.getByRole("textbox", { name: "To", exact: true });
  await recipient.fill("office@example");
  await page.getByRole("button", { name: "Approve and send" }).click();
  await expect(recipient).toHaveAccessibleDescription(/^Enter one email/);
  await expect(recipient).toBeFocused();
  await openFromMenu(page, "Vendors");
  await page.goBack();
  await expect(recipient).toHaveValue("office@example");
});

test("nothing typed is left after signing out", async ({ page }) => {
  await openSample(page);
  let questions = 0;
  page.on("dialog", async (dialog) => {
    questions += 1;
    await dialog.dismiss();
  });
  await page.getByLabel("Insured", { exact: true }).fill("Typed by a person");
  await openFromMenu(page, "Vendors");
  await page.getByRole("searchbox").fill("northwind");

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
  // The next person uses the same tab, without loading a page anew.
  await page.getByRole("link", { name: "Coverlane" }).click();
  await tryDemo(page);
  await openFromMenu(page, "Vendors");
  await expect(page.getByRole("searchbox")).toHaveValue("");
  await page.reload();
  expect(questions).toBe(0);
});

test("rejecting an email asks first", async ({ page }) => {
  await openEmail(page);
  const reject = page.getByRole("button", { name: "Reject", exact: true });
  const question = page.getByRole("alertdialog", {
    name: "Reject this email?",
  });
  await reject.click();
  await expect(question).toContainText("cannot be undone");
  await question.getByRole("button", { name: "Keep it" }).click();
  await expect(question).toHaveCount(0);
  await expect(reject).toBeFocused();

  await page.keyboard.press("Enter");
  await expect(question).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(question).toHaveCount(0);
  // Nothing was decided.
  await page.reload();
  await expect(
    page.getByRole("button", { name: "Approve and send" }),
  ).toBeEnabled();

  await reject.click();
  await question.getByRole("button", { name: "Reject email" }).click();
  await expect(
    page.getByRole("heading", { name: "Email rejected, not sent" }),
  ).toBeVisible();
  // The form is gone, and the next Tab goes to what took its place.
  await expect(page.locator("#work")).toBeFocused();
});

test("the keyboard keeps its place after saving, and saves once", async ({
  page,
}) => {
  await openDemo(page);
  await openFromMenu(page, "Settings");
  let sent = 0;
  let release = () => {};
  const isReleased = new Promise<void>((resolve) => (release = resolve));
  await page.route("**/settings", async (route) => {
    if (route.request().method() === "POST") {
      sent += 1;
      await isReleased;
    }
    await route.continue();
  });

  const save = page.getByRole("button", { name: "Save requirements" });
  await save.focus();
  await page.keyboard.press("Enter");
  const saving = page.getByRole("button", { name: "Saving…" });
  await expect(saving).toBeFocused();
  await page.keyboard.press("Enter");
  // The same from a field, where Enter sends the form too.
  await page.getByLabel("Auto liability limit").press("Enter");
  await saving.focus();
  release();
  await expect(page.getByText("Saved. New checks")).toBeVisible();
  await expect(save).toBeFocused();
  expect(sent).toBe(1);
});

test("a form leads to the field that is wrong", async ({ page }) => {
  await openDemo(page);
  await openFromMenu(page, "Settings");
  const limit = page.getByLabel("Auto liability limit");
  for (const wrong of ["a million", "2,000,000,000"]) {
    await limit.fill(wrong);
    await page.getByRole("button", { name: "Save requirements" }).click();
    await expect(limit).toHaveAttribute("aria-invalid", "true");
    await expect(limit).toBeFocused();
    await expect(limit).toHaveAccessibleDescription(/up to \$1,000,000,000/);
    await expect(limit).toHaveValue(wrong);
    await expect(page.locator("[aria-invalid=true]")).toHaveCount(1);
  }

  // A browser accepts this one, but the API does not.
  await page.goto("/vendors/new");
  await page.getByLabel("Company name").fill("Harbor Example Plumbing");
  const email = page.getByLabel("Contact email");
  await email.fill("office@example");
  await page.getByRole("button", { name: "Add vendor" }).click();
  await expect(email).toBeFocused();
  await expect(email).toHaveAccessibleDescription(/such as office@example.com/);
  await expect(page.locator("[aria-invalid=true]")).toHaveCount(1);
  const name = page.getByLabel("Company name");
  await expect(name).toHaveValue("Harbor Example Plumbing");

  // As if copied from two cells of a table.
  await name.fill("Harbor Example\tPlumbing");
  await email.fill("office@example.com");
  await page.getByRole("button", { name: "Add vendor" }).click();
  await expect(name).toBeFocused();
  await expect(name).toHaveAccessibleDescription(/without tabs/);
  await expect(page.locator("[aria-invalid=true]")).toHaveCount(1);
});

/** Unlike `page.reload()`, this does not wait for a page that never comes. */
async function askToReload(page: Page) {
  await page.evaluate(() => setTimeout(() => window.location.reload()));
}
