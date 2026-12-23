import "server-only";

import { unstable_rethrow } from "next/navigation";

import { requireAccessToken } from "@/lib/session";

import { callApi } from "./client";
import type { components } from "./schema";
import { apiUrl, TIMEOUT_MS } from "./settings";

type Schemas = components["schemas"];
export type Review = Schemas["ReviewResponse"];
export type ReviewedField = Schemas["FieldResponse"];
export type FieldName = ReviewedField["name"];
export type Finding = Schemas["FindingResponse"];
export type Email = Schemas["EmailResponse"];
export type Confirmation = Schemas["Confirmation"];
export type Run = Schemas["RunResponse"];
export type EmailDecision = Schemas["Approval"] | Schemas["Rejection"];

// The API waits up to 15 seconds each to reach Storage and to receive the file.
const CERTIFICATE_TIMEOUT_MS = 35_000;

const forCheck = (checkId: string) => ({
  params: { path: { check_id: checkId } },
});

export function getCheck(checkId: string) {
  return callApi("Loading a check", (client) =>
    client.GET("/checks/{check_id}", forCheck(checkId)),
  );
}

export function getCertificate(checkId: string) {
  return callApi(
    "Loading a certificate",
    (client) =>
      client.GET("/checks/{check_id}/certificate", {
        ...forCheck(checkId),
        parseAs: "arrayBuffer",
      }),
    CERTIFICATE_TIMEOUT_MS,
  );
}

export function confirmFields(checkId: string, confirmation: Confirmation) {
  return callApi("Confirming fields", (client) =>
    client.POST("/checks/{check_id}/confirmation", {
      ...forCheck(checkId),
      body: confirmation,
    }),
  );
}

export function decideOnEmail(checkId: string, decision: EmailDecision) {
  return callApi("Deciding on an email", (client) =>
    client.POST("/checks/{check_id}/decision", {
      ...forCheck(checkId),
      body: decision,
    }),
  );
}

export function retryCheck(checkId: string) {
  return callApi("Trying a check again", (client) =>
    client.POST("/checks/{check_id}/retry", forCheck(checkId)),
  );
}

export function getRun(checkId: string) {
  return callApi("Loading a run", (client) =>
    client.GET("/checks/{check_id}/run", forCheck(checkId)),
  );
}

/** Returns the run's live steps, or null if there is no stream. It ends when the signal aborts. */
export async function watchRun(
  checkId: string,
  signal: AbortSignal,
): Promise<ReadableStream | null> {
  // Limits only the wait for an answer. The stream itself lasts for minutes.
  const unanswered = new AbortController();
  const timer = setTimeout(() => unanswered.abort(), TIMEOUT_MS);
  try {
    const token = await requireAccessToken();
    const response = await fetch(
      `${apiUrl()}/checks/${encodeURIComponent(checkId)}/run/events`,
      {
        headers: { Authorization: `Bearer ${token}` },
        cache: "no-store",
        signal: AbortSignal.any([signal, unanswered.signal]),
      },
    );
    if (response.ok) return response.body;
    console.warn("Watching a run failed", response.status);
    await response.body?.cancel();
  } catch (error) {
    // Next.js redirects by throwing.
    unstable_rethrow(error);
    if (!signal.aborted) {
      console.warn(
        "Watching a run failed",
        error instanceof Error ? error.name : "unknown error",
      );
    }
  } finally {
    clearTimeout(timer);
  }
  return null;
}
