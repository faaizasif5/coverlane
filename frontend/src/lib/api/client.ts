import "server-only";

import { redirect } from "next/navigation";
import createClient, { type Client } from "openapi-fetch";

import { requireAccessToken } from "@/lib/session";
import { AuthUnavailableError } from "@/lib/supabase/client";

import type { components, paths } from "./schema";
import { apiUrl, TIMEOUT_MS } from "./settings";

export type ApiProblem =
  // The API understood the request and said no. The code says why.
  { status: "refused"; code: string } | { status: "unavailable" };
export type ApiResult<Data> = { status: "ok"; data: Data } | ApiProblem;

interface Reply<Data> {
  data?: Data;
  error?: components["schemas"]["ErrorResponse"];
  response: Response;
}

/**
 * Calls the API as the signed-in user, or shows the sign-in page if there is none. Shows the
 * welcome page to a user without an organization, and says so if a guest's demo has ended.
 * The name is only for the logs.
 */
export async function callApi<Data>(
  name: string,
  request: (client: Client<paths>) => Promise<Reply<Data>>,
  timeoutMs = TIMEOUT_MS,
): Promise<ApiResult<Data>> {
  let token;
  try {
    token = await requireAccessToken();
  } catch (error) {
    if (!(error instanceof AuthUnavailableError)) throw error;
    console.warn("Supabase Auth is unavailable");
    return { status: "unavailable" };
  }

  const client = createClient<paths>({
    baseUrl: apiUrl(),
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
    signal: AbortSignal.timeout(timeoutMs),
  });
  let reply;
  try {
    reply = await request(client);
  } catch (error) {
    console.warn(
      `${name} failed`,
      error instanceof Error ? error.name : "unknown error",
    );
    return { status: "unavailable" };
  }

  const { data, error, response } = reply;
  // An answer without content, such as 204, has no data.
  if (response.ok) return { status: "ok", data: data as Data };
  if (response.status === 401) {
    // We have just checked the session, so this points to different settings or clocks.
    console.warn("The API refused a session that Supabase Auth accepts");
    redirect("/sign-in?reason=refused");
  }
  // A new user has to name their company before anything else works.
  if (error?.code === "no_organization") redirect("/welcome");
  if (error?.code === "demo_ended") redirect("/demo-ended");
  if (response.status < 500 && error?.code) {
    return { status: "refused", code: error.code };
  }
  console.warn(`${name} failed`, response.status);
  return { status: "unavailable" };
}
