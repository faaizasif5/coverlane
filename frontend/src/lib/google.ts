import { createHash, randomBytes } from "node:crypto";

const TIME_LIMIT_MS = 5_000;

/** The random values of one attempt to sign in. Only the browser that started it has them. */
export interface StartedSignIn {
  /** Comes back from Google as it is, which shows that this browser started the attempt. */
  state: string;
  /** Google puts its hash into the proof, so an old proof cannot be used again. */
  nonce: string;
  /** Google wants it for the one-time code, so a stolen code is worth nothing (PKCE). */
  verifier: string;
}

/** Makes the address of Google's page. Google sends people back to `returnUrl`. */
export function startSignIn(
  clientId: string,
  returnUrl: string,
): { url: string; started: StartedSignIn } {
  const started = {
    state: randomValue(),
    nonce: randomValue(),
    verifier: randomValue(),
  };
  const url = new URL("https://accounts.google.com/o/oauth2/v2/auth");
  url.search = new URLSearchParams({
    client_id: clientId,
    redirect_uri: returnUrl,
    response_type: "code",
    scope: "openid email profile",
    prompt: "select_account",
    state: started.state,
    nonce: sha256(started.nonce).digest("hex"),
    code_challenge: sha256(started.verifier).digest("base64url"),
    code_challenge_method: "S256",
  }).toString();
  return { url: url.toString(), started };
}

/** Reads the way back from Google. Only the browser that started has the matching values. */
export function readReturn(
  params: URLSearchParams,
  started: StartedSignIn | undefined,
): { code: string } | { reason: "not_accepted" | "not_finished" } {
  const code = params.get("code");
  if (!code) return { reason: "not_finished" };
  if (!started || params.get("state") !== started.state) {
    return { reason: "not_accepted" };
  }
  return { code };
}

export type GoogleTokens =
  { idToken: string; accessToken?: string } | { problem: string };

/**
 * Swaps Google's one-time code for the proof of who the person is. Supabase checks that proof.
 * A problem is "unavailable", or a short code that is safe to log.
 */
export async function fetchTokens(
  client: { id: string; secret: string },
  {
    code,
    verifier,
    returnUrl,
  }: { code: string; verifier: string; returnUrl: string },
  fetcher: typeof fetch = fetch,
): Promise<GoogleTokens> {
  let answer: unknown;
  try {
    const response = await fetcher("https://oauth2.googleapis.com/token", {
      method: "POST",
      body: new URLSearchParams({
        grant_type: "authorization_code",
        client_id: client.id,
        client_secret: client.secret,
        code,
        code_verifier: verifier,
        redirect_uri: returnUrl,
      }),
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(TIME_LIMIT_MS),
    });
    if (response.status >= 500) return { problem: "unavailable" };
    answer = await response.json();
  } catch (error) {
    // It answered, but not with data.
    if (error instanceof SyntaxError) return { problem: "refused" };
    return { problem: "unavailable" };
  }

  const { id_token, access_token, error } = (answer ?? {}) as Record<
    string,
    unknown
  >;
  if (typeof id_token === "string") {
    return {
      idToken: id_token,
      ...(typeof access_token === "string" && { accessToken: access_token }),
    };
  }
  const isCode = typeof error === "string" && /^[a-z_]{1,40}$/.test(error);
  return { problem: isCode ? error : "refused" };
}

function randomValue(): string {
  return randomBytes(32).toString("base64url");
}

function sha256(value: string) {
  return createHash("sha256").update(value);
}
