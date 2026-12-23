"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import {
  addVendor,
  type Sample,
  startSample,
  updateVendor,
  uploadCertificate,
  type VendorDetails,
} from "@/lib/api/vendors";
import { type ActionResult, explain } from "@/lib/explain-problem";

export interface VendorFormState {
  // Shown again after a failed attempt, so nothing must be retyped.
  details: VendorDetails;
  error?: string;
}

export async function saveNewVendor(
  _previous: VendorFormState,
  form: FormData,
): Promise<VendorFormState> {
  const details = readDetails(form);
  const result = await addVendor(details);
  if (result.status !== "ok")
    return { details, error: explain(result, DETAILS_NEEDED) };
  redirect(`/vendors/${result.data.id}`);
}

export async function saveVendor(
  vendorId: string,
  _previous: VendorFormState,
  form: FormData,
): Promise<VendorFormState> {
  const details = readDetails(form);
  const result = await updateVendor(vendorId, details);
  if (result.status !== "ok")
    return { details, error: explain(result, DETAILS_NEEDED) };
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
    return { error: explain(result, "Enter a valid date.") };
  }
  refresh();
  return {};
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

const DETAILS_NEEDED =
  "Enter a name of up to 200 characters and one email address, such as office@example.com.";
