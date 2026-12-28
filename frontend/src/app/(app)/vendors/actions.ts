"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import {
  addVendor,
  deleteVendor,
  type Sample,
  startSample,
  updateVendor,
  uploadCertificate,
  type VendorDetails,
} from "@/lib/api/vendors";
import type { ApiProblem } from "@/lib/api/client";
import {
  type ActionResult,
  EMAIL_NEEDED,
  explain,
  isInvalid,
  NAME_NEEDED,
} from "@/lib/explain-problem";

export interface VendorFormState {
  // Shown again after a failed attempt, so nothing must be retyped.
  details: VendorDetails;
  /** What is wrong with one of them. */
  wrong?: Partial<Record<keyof VendorDetails, string>>;
  error?: string;
}

export async function saveNewVendor(
  _previous: VendorFormState,
  form: FormData,
): Promise<VendorFormState> {
  const details = readDetails(form);
  const result = await addVendor(details);
  if (result.status !== "ok") return refused(details, result);
  redirect(`/vendors/${result.data.id}`);
}

export async function saveVendor(
  vendorId: string,
  _previous: VendorFormState,
  form: FormData,
): Promise<VendorFormState> {
  const details = readDetails(form);
  const result = await updateVendor(vendorId, details);
  if (result.status !== "ok") return refused(details, result);
  redirect(`/vendors/${vendorId}`);
}

/** Whoever deleted it first, it is gone. */
export async function removeVendor(vendorId: string): Promise<ActionResult> {
  const result = await deleteVendor(vendorId);
  const isGone = result.status === "refused" && result.code === "not_found";
  return result.status === "ok" || isGone ? {} : { error: explain(result) };
}

export async function upload(
  vendorId: string,
  form: FormData,
): Promise<ActionResult> {
  const file = form.get("certificate");
  if (!(file instanceof File)) return { error: "Choose a PDF file." };

  const asOf = String(form.get("as_of") ?? "");
  const result = await uploadCertificate(vendorId, asOf, file);
  if (result.status !== "ok") {
    // The page may have been open while the last one was used elsewhere.
    if (result.status === "refused" && result.code === "upload_limit") {
      refresh();
    }
    return { error: explain(result, "Enter a valid date.") };
  }
  // Going back must show the new check.
  refresh();
  redirect(`/checks/${result.data.id}`);
}

export async function checkSample(
  vendorId: string,
  form: FormData,
): Promise<ActionResult> {
  // The API refuses anything that is not a sample.
  const sample = String(form.get("sample")) as Sample;
  const result = await startSample(vendorId, sample);
  if (result.status !== "ok") return { error: explain(result) };
  redirect(`/checks/${result.data.id}`);
}

function readDetails(form: FormData): VendorDetails {
  return {
    name: String(form.get("name") ?? ""),
    contact_email: String(form.get("contact_email") ?? ""),
  };
}

/** The API does not say which one it refused. A browser already asks for both. */
function refused(details: VendorDetails, problem: ApiProblem): VendorFormState {
  if (!isInvalid(problem)) return { details, error: explain(problem) };
  // Other control characters are refused too, but only a tab can be pasted by accident.
  const isName =
    /[\p{L}\p{N}_]/u.test(details.name) && !/\p{Cc}/u.test(details.name.trim());
  return {
    details,
    wrong: isName ? { contact_email: EMAIL_NEEDED } : { name: NAME_NEEDED },
  };
}
