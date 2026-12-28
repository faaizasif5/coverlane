import { createHash } from "node:crypto";

import { expect, type Page, test } from "@playwright/test";

import { fetchTokens, readReturn, startSignIn } from "../src/lib/google";

// The same web app with other settings. See playwright.config.ts.
const WITH_GOOGLE = "http://localhost:3101";
const WITHOUT_GOOGLE_SECRET = "http://localhost:3102";
const COOKIE = "google-sign-in";

const CLIENT = { id: "client-1", secret: "secret-1" };
const RETURN_URL = "https://example.com/auth/google";

test("Google gets only hashes of what proves the way back", () => {
  const { url, started } = startSignIn(CLIENT.id, RETURN_URL);
  const { origin, pathname, searchParams } = new URL(url);

  expect(origin + pathname).toBe(
    "https://accounts.google.com/o/oauth2/v2/auth",
  );
  expect(Object.fromEntries(searchParams)).toEqual({
    client_id: "client-1",
    redirect_uri: RETURN_URL,
    response_type: "code",
    scope: "openid email profile",
    prompt: "select_account",
    state: started.state,
    // Supabase compares it with this form of the value that it gets from us.
    nonce: createHash("sha256").update(started.nonce).digest("hex"),
    code_challenge: createHash("sha256")
      .update(started.verifier)
      .digest("base64url"),
    code_challenge_method: "S256",
  });
  const again = startSignIn(CLIENT.id, RETURN_URL).started;
  const values = [...Object.values(started), ...Object.values(again)];
  expect(new Set(values).size).toBe(6);
  for (const value of values) expect(value).toHaveLength(43);
});

test("only the browser that started signing in can go on with it", () => {
  const { started } = startSignIn(CLIENT.id, RETURN_URL);
  const read = (query: string, from: typeof started | undefined = started) =>
    readReturn(new URLSearchParams(query), from);

  expect(read(`code=code-1&state=${started.state}`)).toEqual({
    code: "code-1",
  });
  const refused = { reason: "not_accepted" };
  expect(read("code=code-1&state=another")).toEqual(refused);
  expect(read("code=code-1&state=")).toEqual(refused);
  expect(read("code=code-1")).toEqual(refused);
  expect(
    readReturn(new URLSearchParams("code=code-1&state=another"), undefined),
  ).toEqual(refused);
  expect(read(`error=access_denied&state=${started.state}`)).toEqual({
    reason: "not_finished",
  });
});

test("the one-time code is swapped with the secret, in the request to Google", async () => {
  let sent: Request | undefined;
  const result = await swap((request) => {
    sent = request;
    return Response.json({ id_token: "id-1", access_token: "access-1" });
  });

  expect(result).toEqual({ idToken: "id-1", accessToken: "access-1" });
  expect(sent?.url).toBe("https://oauth2.googleapis.com/token");
  expect(sent?.method).toBe("POST");
  expect(Object.fromEntries(new URLSearchParams(await sent?.text()))).toEqual({
    grant_type: "authorization_code",
    client_id: "client-1",
    client_secret: "secret-1",
    code: "code-1",
    code_verifier: "verifier-1",
    redirect_uri: RETURN_URL,
  });
});

for (const { name, answer, problem } of [
  {
    name: "a refusal",
    answer: () => Response.json({ error: "invalid_grant" }, { status: 400 }),
    problem: "invalid_grant",
  },
  {
    // It goes to the log, so it must be a code and nothing else.
    name: "a refusal in other words",
    answer: () => Response.json({ error: "for a@b.com" }, { status: 400 }),
    problem: "refused",
  },
  {
    name: "an answer without a proof",
    answer: () => Response.json({ access_token: "access-1" }),
    problem: "refused",
  },
  {
    name: "a page instead of data",
    answer: () => new Response("<html>", { status: 200 }),
    problem: "refused",
  },
  {
    name: "a problem at Google",
    answer: () => new Response("", { status: 503 }),
    problem: "unavailable",
  },
  {
    name: "no answer",
    answer: () => {
      throw new TypeError("fetch failed");
    },
    problem: "unavailable",
  },
]) {
  test(`${name} from Google signs nobody in`, async () => {
    expect(await swap(answer)).toEqual({ problem });
  });
}

test("signing in with Google comes back to our own address", async ({
  page,
}) => {
  const google = await startInBrowser(page);
  expect(google.searchParams.get("redirect_uri")).toBe(
    "http://localhost:3100/auth/google",
  );
  const [cookie] = await startedCookies(page);
  expect(cookie).toMatchObject({
    httpOnly: true,
    secure: true,
    sameSite: "Lax",
    path: "/auth/google",
  });
  expect(cookie?.expires).toBeLessThan(Date.now() / 1000 + 601);
  expect(google.href).not.toContain("e2e-google-secret");

  // Whoever cancels at Google can start again, but not go on with the old attempt.
  const state = google.searchParams.get("state") ?? "";
  await comeBack(page, `error=access_denied&state=${state}`);
  await expect(page).toHaveURL(`${WITH_GOOGLE}/sign-in?reason=not_finished`);
  await expect(page.getByText("Signing in was not finished.")).toBeVisible();
  expect(await startedCookies(page)).toHaveLength(0);
});

test("a forged way back from Google signs nobody in and leads nowhere else", async ({
  page,
}) => {
  // Nothing was started in this browser, such as with a link from somebody else.
  await comeBack(page, "code=forged&state=forged&next=https://example.com");
  await expect(page).toHaveURL(`${WITH_GOOGLE}/sign-in?reason=not_accepted`);

  // It was started, but this is not the way back from it.
  for (const query of ["code=forged&state=forged", "code=forged"]) {
    await startInBrowser(page);
    await comeBack(page, query);
    await expect(page).toHaveURL(`${WITH_GOOGLE}/sign-in?reason=not_accepted`);
    expect(await startedCookies(page)).toHaveLength(0);
  }
  await page.goto(`${WITH_GOOGLE}/dashboard`);
  await expect(page).toHaveURL(/\/sign-in$/);
});

test("Google is not offered while a setting is missing", async ({ page }) => {
  await page.goto(`${WITHOUT_GOOGLE_SECRET}/sign-in`);
  await expect(page.getByLabel("Email")).toBeVisible();
  await expect(page.getByRole("button", { name: /Google/ })).toHaveCount(0);
  await page.goto(`${WITHOUT_GOOGLE_SECRET}/auth/google?code=a&state=b`);
  await expect(page).toHaveURL(`${WITHOUT_GOOGLE_SECRET}/sign-in`);
});

function swap(answer: (request: Request) => Response) {
  return fetchTokens(
    CLIENT,
    { code: "code-1", verifier: "verifier-1", returnUrl: RETURN_URL },
    async (input, init) => answer(new Request(input, init)),
  );
}

/** Goes as far as Google's page, which is a stand-in, and returns its address. */
async function startInBrowser(page: Page): Promise<URL> {
  await page.route("https://accounts.google.com/**", (route) =>
    route.fulfill({ contentType: "text/html", body: "Google" }),
  );
  await page.goto(`${WITH_GOOGLE}/sign-in`);
  await page.getByRole("button", { name: "Continue with Google" }).click();
  await page.waitForURL("https://accounts.google.com/**");
  return new URL(page.url());
}

async function comeBack(page: Page, query: string) {
  await page.goto(`${WITH_GOOGLE}/auth/google?${query}`);
}

async function startedCookies(page: Page) {
  const cookies = await page.context().cookies(`${WITH_GOOGLE}/auth/google`);
  return cookies.filter(({ name }) => name === COOKIE);
}
