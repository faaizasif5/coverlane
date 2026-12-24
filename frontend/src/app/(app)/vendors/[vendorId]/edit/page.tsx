import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadProblem } from "@/components/load-problem";
import { Loading } from "@/components/notice";
import { type Crumb, Page } from "@/components/page";
import { brand } from "@/lib/brand";

import { saveVendor } from "../../actions";
import { VendorForm } from "../../vendor-form";
import { loadVendor } from "../load-vendor";

export const metadata: Metadata = { title: `Edit vendor | ${brand.name}` };

const TITLE = "Edit vendor";
const CRUMBS: Crumb[] = [{ label: "Vendors", href: "/vendors" }];

export default function EditVendorPage({
  params,
}: PageProps<"/vendors/[vendorId]/edit">) {
  return (
    <Suspense
      fallback={
        <Page crumbs={CRUMBS} title={TITLE}>
          <Loading />
        </Page>
      }
    >
      <EditForm params={params} />
    </Suspense>
  );
}

async function EditForm({
  params,
}: Pick<PageProps<"/vendors/[vendorId]/edit">, "params">) {
  const { vendorId } = await params;
  const result = await loadVendor(vendorId);
  if (result.status !== "ok") {
    return (
      <Page crumbs={CRUMBS} title={TITLE}>
        <LoadProblem />
      </Page>
    );
  }

  const { name, contact_email } = result.data;
  const vendor = { label: name, href: `/vendors/${vendorId}` };
  return (
    <Page crumbs={[...CRUMBS, vendor]} title={TITLE}>
      <VendorForm
        save={saveVendor.bind(null, vendorId)}
        details={{ name, contact_email }}
        submitLabel="Save changes"
        cancelHref={vendor.href}
      />
    </Page>
  );
}
