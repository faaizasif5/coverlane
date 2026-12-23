import "server-only";

import { notFound } from "next/navigation";

import { getVendor } from "@/lib/api/vendors";

/** Shows the "not found" page if there is no such vendor, or the address is mistyped. */
export async function loadVendor(vendorId: string) {
  const result = await getVendor(vendorId);
  if (
    result.status === "refused" &&
    ["not_found", "invalid_request"].includes(result.code)
  ) {
    notFound();
  }
  return result;
}
