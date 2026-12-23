import type { Metadata } from "next";

import { brand } from "@/lib/brand";

import { saveNewVendor } from "../actions";
import { VendorForm } from "../vendor-form";

export const metadata: Metadata = { title: `Add vendor | ${brand.name}` };

export default function NewVendorPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Add vendor</h1>
      <VendorForm
        save={saveNewVendor}
        details={{ name: "", contact_email: "" }}
        submitLabel="Add vendor"
        cancelHref="/dashboard"
      />
    </div>
  );
}
