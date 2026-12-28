import { createServer } from "node:http";

import { expect, type Page, test } from "@playwright/test";

import { tryDemo } from "./demo";
import { accessToken, expireSession } from "./session";

const VENDOR = "Northwind Example Roofing LLC";
// The same web app with other settings. See playwright.config.ts.
const WITH_BOT_CHECK = "http://localhost:3101";
const WITHOUT_API = "http://localhost:3102";
const WITHOUT_AUTH = "http://localhost:3103";
// A guest can open them all. Without a session, "/welcome" leads to signing in.
const PUBLIC_PAGES = [
  "/",
  "/privacy",
  "/terms",
  "/sign-in",
  "/demo-ended",
  "/welcome",
];

test("the demo opens once the app has woken up", async ({ page }) => {
  await answerStatus(page, [false, false, true]);
  await page.goto("/");
  await expect(
    page.getByText("Waking up. This can take a minute"),
  ).toBeVisible();

  await tryDemo(page);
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
  await tryDemo(page);
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();

  await answerStatus(page, [false, true]);
  let reloads = 0;
  page.on("request", (request) => {
    // The menu also loads the page ahead of time, which is no reload.
    const isAhead = "next-router-prefetch" in request.headers();
    if (request.url().includes("/dashboard?_rsc=") && !isAhead) reloads += 1;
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

  await tryDemo(page);
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
  expect(scripts.loaded).toBe(1);

  // Coming back needs no new account, so also no check.
  await page.goto(`${WITH_BOT_CHECK}/`);
  await tryDemo(page);
  await expect(page.getByRole("link", { name: VENDOR })).toBeVisible();
  expect(scripts.loaded).toBe(1);
});

test("the demo stays closed without the bot check", async ({ page }) => {
  await replaceBotCheck(page, "options['error-callback']('110200')");
  await page.goto(`${WITH_BOT_CHECK}/`);
  await tryDemo(page);
  await expect(
    page.getByText("We could not check that you are not a bot"),
  ).toBeVisible();
  await expect(page).toHaveURL(`${WITH_BOT_CHECK}/`);

  // Our server refuses too, whatever the page sends.
  await replaceBotCheck(page, "options.callback('')");
  await page.reload();
  await tryDemo(page);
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
  await tryDemo(page);
  await asked;
  await page.clock.fastForward("00:20");
  await expect(
    page.getByText("We could not check that you are not a bot"),
  ).toBeVisible();
});

test("the demo says why a slow bot check takes long", async ({ page }) => {
  await page.clock.install();
  const message = page.getByText("Checking that you are not a bot");
  await replaceBotCheck(page, "window.botCheck = options");
  await page.goto(`${WITH_BOT_CHECK}/`);

  // A quick answer shows no message, also not later.
  await startCheck();
  await expect(message).toHaveCount(0);
  await failCheck();
  await page.clock.runFor("00:04");
  await expect(message).toHaveCount(0);

  await startCheck();
  await page.clock.fastForward("00:03");
  await expect(message).toBeVisible();
  await failCheck();
  await expect(message).toHaveCount(0);

  await startCheck();
  await page.clock.fastForward("00:03");
  await expect(message).toBeVisible();
  await page.evaluate("botCheck.callback('a-token')");
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();

  async function startCheck() {
    await page.evaluate("delete window.botCheck");
    await tryDemo(page);
    await page.waitForFunction("window.botCheck");
  }

  async function failCheck() {
    await page.evaluate("botCheck['error-callback']('110200')");
    await expect(
      page.getByText("We could not check that you are not a bot"),
    ).toBeVisible();
  }
});

test("the privacy page says who gets the data, not how the app is built", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("contentinfo")
    .getByRole("link", { name: "Privacy" })
    .click();
  await expect(page.getByRole("heading", { name: "Privacy" })).toBeVisible();
  const text = page.getByRole("main");
  for (const fact of [
    "outside AI service",
    "The text is sent as it is",
    "it can miss some",
    "after 24 hours",
    "until you delete it",
    "a person’s name can stay visible",
    "no backups",
    "see your IP address",
    "that keep you signed in",
  ]) {
    await expect(text).toContainText(fact);
  }
  await expect(text).not.toContainText(
    /groq|supabase|vercel|render\b|cloudflare/i,
  );
});

test("the terms say what this early version is", async ({ page }) => {
  await page.goto("/sign-in");
  const main = page.getByRole("main");
  await expect(main.getByRole("link", { name: "privacy page" })).toBeVisible();
  await main.getByRole("link", { name: "terms" }).click();
  await expect(page).toHaveURL("/terms");
  await expect(page.getByRole("heading", { name: "Terms" })).toBeVisible();
  for (const fact of [
    "early version",
    "keep your originals",
    "It can be wrong",
    "not insurance or legal advice",
    "that you may share",
  ]) {
    await expect(main).toContainText(fact);
  }
});

test("no public page talks like a demonstration or about money", async ({
  page,
}) => {
  await page.goto("/");
  await tryDemo(page);
  await page.waitForURL("**/vendors/*");
  for (const path of PUBLIC_PAGES) {
    await page.goto(path);
    await expect(page).toHaveURL(path);
    await expect(page.locator("body"), path).not.toContainText(
      /demonstration|portfolio|(use|only) made-up|real certificates|\bfree\b|\btrial\b|\bpric(e|ing)\b/i,
    );
  }
});

test("a visitor finds the way to check their own certificate", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByText("No account needed for the demo.")).toBeVisible();
  await expect(page.getByText("You send the email")).toBeVisible();
  await expect(
    page.getByText("In the demo, you approve it, and it goes to a test"),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Check your own certificate" })
    .first()
    .click();
  await expect(page).toHaveURL("/sign-in");
});

test("the sign-in page explains itself and what went wrong", async ({
  page,
}) => {
  await page.goto("/sign-in");
  await expect(page.getByText("If you are new")).toBeVisible();
  // Next.js has an alert of its own, which is empty.
  const problem = page.getByRole("main").getByRole("alert");
  await expect(problem.filter({ hasText: /./ })).toHaveCount(0);

  await page.goto("/sign-in?reason=not_finished");
  await expect(problem.filter({ hasText: /./ })).toHaveText(
    "Signing in was not finished. Please try again.",
  );
  // Whoever does not want an account finds the demo here too.
  await tryDemo(page);
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
});

test("a shared link has a title and a picture", async ({ page, request }) => {
  await page.goto("/");
  await expect(page).toHaveTitle(/^Coverlane \| ./);
  const content = (name: string) =>
    page.locator(`meta[property="${name}"], meta[name="${name}"]`);
  await expect(content("og:title")).toHaveAttribute("content", /Coverlane/);
  await expect(content("og:image:alt")).toHaveAttribute("content", /expired/);
  await expect(content("twitter:card")).toHaveAttribute(
    "content",
    "summary_large_image",
  );
  for (const picture of [
    await content("og:image").getAttribute("content"),
    await page.locator("link[rel='apple-touch-icon']").getAttribute("href"),
  ]) {
    const response = await request.get(picture ?? "");
    expect(response.headers()["content-type"]).toBe("image/png");
  }

  // Other sites can only load it from the address in the settings, whichever server answered.
  await page.goto(`${WITH_BOT_CHECK}/`);
  await expect(content("og:image")).toHaveAttribute(
    "content",
    /^http:\/\/localhost:3100\//,
  );
});

test("every public page has the same frame", async ({ page }) => {
  await page.goto("/");
  await tryDemo(page);
  await page.waitForURL("**/vendors/*");
  for (const path of PUBLIC_PAGES) {
    await page.goto(path);
    await expect(page).toHaveURL(path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
    await expect(
      page.getByRole("banner").getByRole("link", { name: "Coverlane" }),
      path,
    ).toHaveAttribute("href", "/");
    const footer = page.getByRole("contentinfo");
    await expect(footer).toContainText(
      "An early version. Not insurance or legal advice.",
    );
    for (const name of ["Terms", "Privacy"]) {
      await expect(footer.getByRole("link", { name })).toBeVisible();
    }
  }
});

test("the landing page shows the demo and the gap at once, then the app", async ({
  page,
}) => {
  const demo = page.getByRole("button", { name: "Try the demo" });
  const gap = page.getByText("expired Feb 28, 2026", { exact: true });
  const screen = page.getByRole("img", { name: /^The review screen/ });
  // A phone gets a picture of the phone view, because the wide one would be too small to read.
  for (const { width, height, file } of [
    { width: 375, height: 667, file: /review-screen-phone\./ },
    { width: 1440, height: 900, file: /review-screen\./ },
  ]) {
    await page.setViewportSize({ width, height });
    await page.goto("/");
    await expect(demo.first()).toBeInViewport({ ratio: 1 });
    await expect(gap).toBeInViewport({ ratio: 1 });
    await expect(screen).toHaveCount(1);
    await screen.scrollIntoViewIfNeeded();
    expect(await screen.evaluate(shownFile)).toMatch(file);
    // Whoever read everything does not have to go back up.
    await expect(demo).toHaveCount(2);
  }
});

test("a public page renews a session and keeps it", async ({
  page,
  context,
}) => {
  await page.goto("/");
  await tryDemo(page);
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
  const before = await accessToken(context);
  await expireSession(page);

  // A page cannot store the renewed session itself. Losing it would sign the person out.
  await page.goto("/privacy");
  expect(await accessToken(context)).not.toBe(before);
  await page.goto("/dashboard");
  await expect(page.getByRole("link", { name: VENDOR })).toBeVisible();
});

test("the public pages work while signing in does not", async ({
  page,
  context,
}) => {
  await page.goto("/");
  await tryDemo(page);
  await expect(page.getByRole("heading", { name: VENDOR })).toBeVisible();
  await expireSession(page);
  const before = await accessToken(context);

  const silent = createServer(() => {}).listen(8198, "127.0.0.1");
  try {
    const start = Date.now();
    await page.goto(`${WITHOUT_AUTH}/`);
    // One time limit is 5 seconds, so it was asked only once.
    expect(Date.now() - start).toBeLessThan(9_000);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    expect(await accessToken(context)).toBe(before);
  } finally {
    silent.closeAllConnections();
    silent.close();
  }
});

test("only the host can make the daily call that wakes the app", async ({
  request,
}) => {
  const call = async (headers = {}) => {
    const response = await request.get("/api/keep-awake", {
      headers,
      maxRedirects: 0,
    });
    return response.status();
  };
  expect(await call()).toBe(401);
  expect(await call({ authorization: "Bearer undefined" })).toBe(401);
  expect(await call({ authorization: "Bearer e2e-daily-wrong" })).toBe(401);
  // The same length as what the server compares it with.
  expect(await call({ authorization: "Bearer e2e-daily-calk" })).toBe(401);
  expect(
    await call({ authorization: `Bearer ${process.env.CRON_SECRET}` }),
  ).toBe(200);
});

test("the daily call waits until the API has woken up", async ({ request }) => {
  let isDone = false;
  const answer = request
    .get(`${WITHOUT_API}/api/keep-awake`, {
      headers: { authorization: `Bearer ${process.env.CRON_SECRET}` },
    })
    .finally(() => {
      isDone = true;
    });
  await new Promise((resolve) => setTimeout(resolve, 2_000));
  expect(isDone).toBe(false);

  const asked: (string | undefined)[] = [];
  const api = createServer((incoming, response) => {
    asked.push(incoming.url);
    // Render's own answers while it starts the container are no success either.
    response.writeHead(asked.length === 1 ? 503 : 200).end();
  }).listen(8199, "127.0.0.1");
  try {
    expect((await answer).status()).toBe(200);
    expect(asked).toEqual(["/health", "/health"]);
  } finally {
    api.close();
  }
});

/** The file that the browser chose, once it is loaded. */
async function shownFile(image: HTMLElement | SVGElement) {
  const chosen = image as HTMLImageElement;
  await chosen.decode();
  return new URL(chosen.currentSrc).searchParams.get("url");
}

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
