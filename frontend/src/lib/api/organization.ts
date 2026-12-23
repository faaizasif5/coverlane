import "server-only";

import { redirect } from "next/navigation";
import createClient from "openapi-fetch";
import { cache } from "react";

import { requireAccessToken } from "@/lib/session";

import type { components, paths } from "./schema";
import { apiUrl, TIMEOUT_MS } from "./settings";

type Organization = components["schemas"]["OrganizationResponse"];
type OrganizationResult =
  | { status: "found"; organization: Organization }
  | { status: "none" }
  | { status: "unavailable" };

/** Returns the signed-in user's organization. Asks the API once per page view. */
export const getOrganization = cache(async (): Promise<OrganizationResult> => {
  const token = await requireAccessToken();
  const client = createClient<paths>({ baseUrl: apiUrl() });

  let result;
  try {
    result = await client.GET("/organization", {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch (error) {
    console.warn(
      "Loading the organization failed",
      error instanceof Error ? error.name : "unknown error",
    );
    return { status: "unavailable" };
  }

  if (result.data) return { status: "found", organization: result.data };
  if (result.response.status === 401) redirect("/sign-in");
  if (result.response.status === 403) return { status: "none" };
  console.warn("Loading the organization failed", result.response.status);
  return { status: "unavailable" };
});
