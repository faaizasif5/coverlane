import type { Metadata } from "next";

import { LoadProblem } from "@/components/load-problem";
import { ALL_VENDORS, Page } from "@/components/page";
import { brand } from "@/lib/brand";

import { saveVendor } from "../../actions";
import { VendorForm } from "../../vendor-form";
import { loadVendor } from "../load-vendor";
import { CheckInProgress } from "./check-in-progress";
import { DeleteVendor } from "./delete-vendor";

export const metadata: Metadata = { title: `Edit vendor | ${brand.name}` };

const TITLE = "Edit vendor";
const CRUMBS = [ALL_VENDORS];

export default async function EditVendorPage({
  params,
}: PageProps<"/vendors/[vendorId]/edit">) {
  const { vendorId } = await params;
  const result = await loadVendor(vendorId);
  if (result.status !== "ok") {
    return (
      <Page crumbs={CRUMBS} title={TITLE}>
        <LoadProblem />
      </Page>
    );
  }

  const { name, contact_email, checks } = result.data;
  const vendor = { label: name, href: `/vendors/${vendorId}` };
  return (
    <Page crumbs={[...CRUMBS, vendor]} title={TITLE}>
      <div className="space-y-8 divide-y *:not-last:pb-8">
        <div className="space-y-6">
          <CheckInProgress checks={checks} />
          <VendorForm
            save={saveVendor.bind(null, vendorId)}
            details={{ name, contact_email }}
            submitLabel="Save changes"
            cancelHref={vendor.href}
          />
        </div>
        <DeleteVendor
          vendorId={vendorId}
          name={name}
          checkIds={checks.map(({ id }) => id)}
        />
      </div>
    </Page>
  );
}
