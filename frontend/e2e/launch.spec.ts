import { expect, type Page, test } from "@playwright/test";

const VENDOR = "Northwind Example Roofing LLC";
// The same web app with other settings. See playwright.config.ts.
const WITH_BOT_CHECK = "http://localhost:3101";
const WITHOUT_API = "http://localhost:3102";

test("the demo opens once the app has woken up", async ({ page }) => {
  await answerStatus(page, [false, false, true]);
  await page.goto("/");
  await expect(page.getByText("Waking up. This can take")).toBeVisible();

  await page.getByRole("button", { name: "Try the demo" }).click();
  await expect(page.getByRole("button", { name: "Waking up…" })).toBeDisabled();
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
});

test("a visitor can try again if the app does not wake up", async ({
  page,
}) => {
  await page.clock.install();
  const isAwake = await answerStatus(page, [false]);
  await page.goto("/");
  await expect(page.getByText("Waking up. This can take")).toBeVisible();

  await page.clock.fastForward("04:00");
  await expect(page.getByText("is not answering right now")).toBeVisible();

  isAwake.push(true);
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByText("is not answering right now")).toHaveCount(0);
  await expect(page.getByText("Waking up")).toHaveCount(0);
});

test("a page without its data waits for the app, then reloads once", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();

  await answerStatus(page, [false, true]);
  let reloads = 0;
  page.on("request", (request) => {
    if (request.url().includes("/dashboard?_rsc=")) reloads += 1;
  });
  await page.goto(`${WITHOUT_API}/dashboard`);
  await expect(page.getByText("Waking up. This can take")).toBeVisible();
  // Something else is wrong here, so it must not reload forever.
  await expect(page.getByText("This could not be loaded")).toBeVisible();
  await page.waitForTimeout(2_000);
  expect(reloads).toBe(1);
});

test("the demo opens after the bot check", async ({ page }) => {
  const scripts = await replaceBotCheck(page, "options.callback('a-token')");
  await page.goto(`${WITH_BOT_CHECK}/`);
  // Cloudflare learns nothing about people who only read the page.
  expect(scripts.loaded).toBe(0);

  await page.getByRole("button", { name: "Try the demo" }).click();
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
  expect(scripts.loaded).toBe(1);

  // Coming back needs no new account, so also no check.
  await page.goto(`${WITH_BOT_CHECK}/`);
  await page.getByRole("button", { name: "Try the demo" }).click();
  await expect(page.getByRole("link", { name: VENDOR })).toBeVisible();
  expect(scripts.loaded).toBe(1);
});

test("the demo stays closed without the bot check", async ({ page }) => {
  await replaceBotCheck(page, "options['error-callback']('110200')");
  await page.goto(`${WITH_BOT_CHECK}/`);
  await page.getByRole("button", { name: "Try the demo" }).click();
  await expect(
    page.getByText("We could not check that you are not a bot"),
  ).toBeVisible();
  await expect(page).toHaveURL(`${WITH_BOT_CHECK}/`);

  // Our server refuses too, whatever the page sends.
  await replaceBotCheck(page, "options.callback('')");
  await page.reload();
  await page.getByRole("button", { name: "Try the demo" }).click();
  await expect(
    page.getByText("We could not check that you are not a bot"),
  ).toBeVisible();
});

test("the demo says so if the bot check never loads", async ({ page }) => {
  await page.clock.install();
  await page.route("https://challenges.cloudflare.com/**", () => {
    // Never answers, like some firewalls.
  });
  await page.goto(`${WITH_BOT_CHECK}/`);
  const asked = page.waitForRequest("https://challenges.cloudflare.com/**");
  await page.getByRole("button", { name: "Try the demo" }).click();
  await asked;
  await page.clock.fastForward("00:20");
  await expect(
    page.getByText("We could not check that you are not a bot"),
  ).toBeVisible();
});

test("anyone can read the privacy page", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Privacy" }).click();
  await expect(page.getByRole("heading", { name: "Privacy" })).toBeVisible();
});

/** Answers in this order, and keeps giving the last one. */
async function answerStatus(page: Page, answers: boolean[]) {
  let asked = 0;
  await page.route("**/api-status", (route) => {
    const available = answers[Math.min(asked, answers.length - 1)];
    asked += 1;
    return route.fulfill({ json: { available } });
  });
  return answers;
}

/** Stands in for Cloudflare's script, so that tests need no internet. */
async function replaceBotCheck(page: Page, outcome: string) {
  const scripts = { loaded: 0 };
  await page.route("https://challenges.cloudflare.com/**", (route) => {
    scripts.loaded += 1;
    return route.fulfill({
      contentType: "text/javascript",
      body: `window.turnstile = {
        render(container, options) { setTimeout(() => ${outcome}); return "1"; },
        remove() {},
      };`,
    });
  });
  return scripts;
}
