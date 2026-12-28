import { expect, test } from "@playwright/test";

import { breakCheck, openSample } from "./demo";

test("a check shows its steps while it works, then what it needs", async ({
  page,
}) => {
  await openSample(page);
  await page.getByRole("link", { name: "See each step, or break it" }).click();
  // It stops for about ten seconds, which is long enough to see the steps.
  await breakCheck(page, "The worker crashes");
  const checkUrl = page.url().replace(/\/run$/, "");
  const stream = page.waitForResponse(
    (response) =>
      response.url() === `${checkUrl}/run/events` && response.status() === 200,
  );
  await page.goto(checkUrl);
  await stream;

  const stages = page.getByRole("list", { name: "Stages of this check" });
  const steps = page.getByRole("list", { name: "Steps" });
  await expect(steps.getByText("Certificate read")).toBeVisible();
  await expect(steps.getByRole("status")).toContainText("Waiting about 10");
  await expect(steps).toContainText("A person confirms the fields");
  await expect(stages.getByRole("listitem")).toHaveCount(4);

  // Neither a click nor a reload is needed.
  await expect(
    page.getByRole("button", { name: "Confirm fields" }),
  ).toBeVisible();
  await expect(steps).toHaveCount(0);
  await expect(stages.locator("[aria-current=step]")).toContainText(
    "Compare them with the certificate",
  );
});

test("the stages of a check say what was done and what is left", async ({
  page,
}) => {
  await openSample(page);
  const stages = page.getByRole("list", { name: "Stages of this check" });
  const current = stages.locator("[aria-current=step]");
  await expect(stages).toContainText(/\d+ of 24 fields read clearly/);
  await expect(current).toContainText("You confirm");

  await page
    .getByRole("group", { name: "Auto liability" })
    .getByLabel("Policy number", { exact: true })
    .fill("Corrected 1");
  await page.getByRole("button", { name: "Confirm fields" }).click();
  await expect(current).toContainText("1 issue found");
  await expect(current).toContainText("Decide on the email");
  await expect(stages).toContainText("1 value corrected");
  await expect(stages).toContainText("Compared with your requirements");

  await page.getByRole("button", { name: "Approve and send" }).click();
  await expect(page.getByText("Finished", { exact: true })).toBeVisible();
  await expect(current).toHaveCount(0);
  await expect(stages).not.toContainText("Decide on the email");

  await page.setViewportSize({ width: 375, height: 812 });
  await expect(stages.getByText("You confirm")).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
});
