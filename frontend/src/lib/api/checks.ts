import "server-only";

import { callApi } from "./client";
import type { components } from "./schema";

type Schemas = components["schemas"];
export type Review = Schemas["ReviewResponse"];
export type ReviewedField = Schemas["FieldResponse"];
export type FieldName = ReviewedField["name"];
export type Finding = Schemas["FindingResponse"];
export type Email = Schemas["EmailResponse"];
export type Confirmation = Schemas["Confirmation"];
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
