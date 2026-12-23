"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import {
  type Confirmation,
  confirmFields,
  decideOnEmail,
  type EmailDecision,
  retryCheck,
} from "@/lib/api/checks";
import type { ApiResult } from "@/lib/api/client";
import { type Fault, startSample } from "@/lib/api/vendors";
import { type ActionResult, explain } from "@/lib/explain-problem";

export async function retry(checkId: string): Promise<ActionResult> {
  return finish(await retryCheck(checkId));
}

export async function confirm(
  checkId: string,
  confirmation: Confirmation,
  isBroken: boolean,
): Promise<ActionResult> {
  const result = await confirmFields(checkId, confirmation);
  if (isBroken && result.status === "ok") showSteps(checkId);
  return finish(result, "Some values are not valid.");
}

export async function decide(
  checkId: string,
  decision: EmailDecision,
  isBroken: boolean,
): Promise<ActionResult> {
  const result = await decideOnEmail(checkId, decision);
  if (isBroken && result.status === "ok") showSteps(checkId);
  return finish(result, "Enter one email address, a subject and a text.");
}

/** Starts another check in which one step fails on purpose (ADR 20). */
export async function breakSample(
  vendorId: string,
  form: FormData,
): Promise<ActionResult> {
  // The API refuses anything that is not a fault.
  const fault = String(form.get("fault")) as Fault;
  const result = await startSample(vendorId, "expired", fault);
  if (result.status !== "ok") return { error: explain(result) };
  showSteps(result.data.id);
}

/** Where someone who broke a check can watch it recover. */
function showSteps(checkId: string): never {
  redirect(`/checks/${checkId}/run`);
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
