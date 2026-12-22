import "server-only";

import createClient from "openapi-fetch";

import type { paths } from "./schema";

const TIMEOUT_MS = 5_000;

export async function isApiAvailable(): Promise<boolean> {
  const baseUrl = process.env.API_URL;
  if (!baseUrl) {
    throw new Error("API_URL is not set");
  }

  try {
    const { response } = await createClient<paths>({ baseUrl }).GET("/health", {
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
