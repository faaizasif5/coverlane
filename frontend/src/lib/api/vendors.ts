import "server-only";

import { callApi } from "./client";
import type { components } from "./schema";

type Schemas = components["schemas"];
export type Check = Schemas["CheckResponse"];
export type CheckInHistory = Schemas["CheckInHistoryResponse"];
export type ListedVendor = Schemas["ListedVendor"];
export type Result = Schemas["ResultResponse"];
export type Rule = Schemas["Rule"];
export type Sample = Schemas["Sample"];
export type Fault = Schemas["Fault"];
export type Uploads = Schemas["UploadsResponse"];
export type VendorDetails = Schemas["VendorDetails"];

// The API waits up to 15 seconds each to reach Storage, send the file and get an answer. Giving up
// before it does would show an error for a check that may still start.
const UPLOAD_TIMEOUT_MS = 60_000;
/** Deleting waits for storage too. Trying again finishes what was left. */
export const DELETE_TIMEOUT_MS = 60_000;

export function listVendors() {
  return callApi("Loading vendors", (client) => client.GET("/vendors"));
}

export function getVendor(vendorId: string) {
  return callApi("Loading a vendor", (client) =>
    client.GET("/vendors/{vendor_id}", {
      params: { path: { vendor_id: vendorId } },
    }),
  );
}

export function addVendor(details: VendorDetails) {
  return callApi("Adding a vendor", (client) =>
    client.POST("/vendors", { body: details }),
  );
}

export function updateVendor(vendorId: string, details: VendorDetails) {
  return callApi("Changing a vendor", (client) =>
    client.PUT("/vendors/{vendor_id}", {
      params: { path: { vendor_id: vendorId } },
      body: details,
    }),
  );
}

/** Deletes the vendor with its checks, files and emails, for good. */
export function deleteVendor(vendorId: string) {
  return callApi(
    "Deleting a vendor",
    (client) =>
      client.DELETE("/vendors/{vendor_id}", {
        params: { path: { vendor_id: vendorId } },
      }),
    DELETE_TIMEOUT_MS,
  );
}

export function startSample(vendorId: string, sample: Sample, fault?: Fault) {
  return callApi("Checking a sample", (client) =>
    client.POST("/vendors/{vendor_id}/samples", {
      params: { path: { vendor_id: vendorId } },
      body: { sample, fault },
    }),
  );
}

export function uploadCertificate(vendorId: string, asOf: string, file: Blob) {
  return callApi(
    "Uploading a certificate",
    (client) =>
      client.POST("/vendors/{vendor_id}/certificates", {
        params: { path: { vendor_id: vendorId }, query: { as_of: asOf } },
        headers: { "Content-Type": "application/pdf" },
        // The generated types describe binary content as a string.
        body: file as unknown as string,
        bodySerializer: (body) => body,
      }),
    UPLOAD_TIMEOUT_MS,
  );
}

export function isChecking({ latest_check }: ListedVendor): boolean {
  return latest_check?.status === "queued";
}
