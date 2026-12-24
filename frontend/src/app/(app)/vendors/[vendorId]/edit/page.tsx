import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadProblem } from "@/components/load-problem";
import { Loading } from "@/components/notice";
import { brand } from "@/lib/brand";

import { saveVendor } from "../../actions";
import { VendorForm } from "../../vendor-form";
import { loadVendor } from "../load-vendor";

export const metadata: Metadata = { title: `Edit vendor | ${brand.name}` };

export default function EditVendorPage({
  params,
}: PageProps<"/vendors/[vendorId]/edit">) {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Edit vendor</h1>
      <Suspense fallback={<Loading />}>
        <EditForm params={params} />
      </Suspense>
    </div>
  );
}

async function EditForm({
  params,
}: Pick<PageProps<"/vendors/[vendorId]/edit">, "params">) {
  const { vendorId } = await params;
  const result = await loadVendor(vendorId);
  if (result.status !== "ok") return <LoadProblem />;

  const { name, contact_email } = result.data;
  return (
    <VendorForm
      save={saveVendor.bind(null, vendorId)}
      details={{ name, contact_email }}
      submitLabel="Save changes"
      cancelHref={`/vendors/${vendorId}`}
    />
  );
}
