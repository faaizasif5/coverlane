import "server-only";

import createClient from "openapi-fetch";

import type { paths } from "./schema";
import { apiUrl, TIMEOUT_MS } from "./settings";

export async function isApiAvailable(): Promise<boolean> {
  const client = createClient<paths>({ baseUrl: apiUrl() });

  try {
    const { response } = await client.GET("/health", {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    return response.ok;
  } catch (error) {
    // A stopped or slow API is an expected state that the page shows.
    console.warn(
      "API health check failed",
      error instanceof Error ? error.name : "unknown error",
    );
    return false;
  }
}
