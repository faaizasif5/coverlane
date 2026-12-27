import type { BrowserContext, Page } from "@playwright/test";

/** The browser's session, as Supabase's library stores it: in one cookie or in several parts. */
async function storedSession(context: BrowserContext) {
  const parts = (await context.cookies())
    .filter(({ name }) => /^sb-.*-auth-token(\.\d+)?$/.test(name))
    .sort((a, b) => a.name.localeCompare(b.name));
  const value = parts.map((part) => part.value).join("");
  const json = Buffer.from(value.replace(/^base64-/, ""), "base64url");
  return { parts, session: JSON.parse(json.toString()) };
}

export async function accessToken(context: BrowserContext): Promise<string> {
  return (await storedSession(context)).session.access_token;
}

/** Lets the session run out, so that whoever needs it next has to renew it. */
export async function expireSession(page: Page) {
  // An open page loads its links ahead of time, which would renew the session at once.
  await page.goto("about:blank");
  const context = page.context();
  const { parts, session } = await storedSession(context);
  const json = JSON.stringify({ ...session, expires_at: 1 });
  let rest = `base64-${Buffer.from(json).toString("base64url")}`;
  const changed = parts.map((part) => {
    const value = rest.slice(0, part.value.length);
    rest = rest.slice(part.value.length);
    return { ...part, value };
  });
  await context.addCookies(changed);
}
