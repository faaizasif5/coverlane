"use server";

import { refresh } from "next/cache";

import {
  type Confirmation,
  confirmFields,
  decideOnEmail,
  type EmailDecision,
  retryCheck,
} from "@/lib/api/checks";
import type { ApiResult } from "@/lib/api/client";
import { type ActionResult, explain } from "@/lib/explain-problem";

export async function retry(checkId: string): Promise<ActionResult> {
  return finish(await retryCheck(checkId));
}

export async function confirm(
  checkId: string,
  confirmation: Confirmation,
): Promise<ActionResult> {
  return finish(
    await confirmFields(checkId, confirmation),
    "Some values are not valid.",
  );
}

export async function decide(
  checkId: string,
  decision: EmailDecision,
): Promise<ActionResult> {
  return finish(
    await decideOnEmail(checkId, decision),
    "Enter one email address, a subject and a text.",
  );
}

function finish(
  result: ApiResult<unknown>,
  invalidRequest?: string,
): ActionResult {
  // Someone else may have done this already, so show the current state either way.
  refresh();
  return result.status === "ok"
    ? {}
    : { error: explain(result, invalidRequest) };
}
