"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import type { ApiProblem } from "@/lib/api/client";
import {
  addVendor,
  retryCheck,
  updateVendor,
  uploadCertificate,
  type VendorDetails,
} from "@/lib/api/vendors";

export interface VendorFormState {
  // Shown again after a failed attempt, so nothing must be retyped.
  details: VendorDetails;
  error?: string;
}

export interface ActionResult {
  error?: string;
}

export async function saveNewVendor(
  _previous: VendorFormState,
  form: FormData,
): Promise<VendorFormState> {
  const details = readDetails(form);
  const result = await addVendor(details);
  if (result.status !== "ok") return { details, error: explain(result) };
  redirect(`/vendors/${result.data.id}`);
}

export async function saveVendor(
  vendorId: string,
  _previous: VendorFormState,
  form: FormData,
): Promise<VendorFormState> {
  const details = readDetails(form);
  const result = await updateVendor(vendorId, details);
  if (result.status !== "ok") return { details, error: explain(result) };
  redirect(`/vendors/${vendorId}`);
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
    return {
      error:
        result.status === "refused" && result.code === "invalid_request"
          ? "Enter a valid date."
          : explain(result),
    };
  }
  refresh();
  return {};
}

export async function retry(checkId: string): Promise<ActionResult> {
  const result = await retryCheck(checkId);
  // Someone else may have tried again already, so show the current state either way.
  refresh();
  return result.status === "ok" ? {} : { error: explain(result) };
}

function readDetails(form: FormData): VendorDetails {
  return {
    name: String(form.get("name") ?? ""),
    contact_email: String(form.get("contact_email") ?? ""),
  };
}

const EXPLANATIONS: Record<string, string> = {
  invalid_request:
    "Enter a name of up to 200 characters and one email address, such as office@example.com.",
  not_found: "This no longer exists.",
  no_organization: "Your account has no organization.",
  no_requirements:
    "Your organization has no requirements to check a certificate against.",
  not_a_pdf: "This is not a PDF. Choose a certificate in PDF format.",
  file_too_large: "The file is larger than 4 MB.",
  cannot_retry: "This check cannot be tried again.",
};

function explain(problem: ApiProblem): string {
  return (
    (problem.status === "refused" && EXPLANATIONS[problem.code]) ||
    "This did not work. Please try again in a moment."
  );
}
