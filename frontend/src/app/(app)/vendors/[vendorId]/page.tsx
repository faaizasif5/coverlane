import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { Loading, LoadProblem } from "@/components/notice";
import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";

import { History } from "./history";
import { loadVendor } from "./load-vendor";
import { SinceTheCheck } from "./since-the-check";
import { UploadForm } from "./upload-form";

export const metadata: Metadata = { title: `Vendor | ${brand.name}` };

export default function VendorPage({
  params,
}: PageProps<"/vendors/[vendorId]">) {
  return (
    <div className="space-y-4">
      <Link
        href="/dashboard"
        className="text-sm text-primary underline-offset-4 hover:underline"
      >
        All vendors
      </Link>
      <Suspense fallback={<Loading />}>
        <Vendor params={params} />
      </Suspense>
    </div>
  );
}

async function Vendor({
  params,
}: Pick<PageProps<"/vendors/[vendorId]">, "params">) {
  const { vendorId } = await params;
  const result = await loadVendor(vendorId);
  if (result.status !== "ok") return <LoadProblem problem={result} />;

  const { name, contact_email, checks, latest_result } = result.data;
  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight break-words">
            {name}
          </h1>
          <p className="break-words text-muted-foreground">{contact_email}</p>
        </div>
        <Button variant="outline" asChild>
          <Link href={`/vendors/${vendorId}/edit`}>Edit vendor</Link>
        </Button>
      </div>
      <div className="grid items-start gap-8 lg:grid-cols-[22rem_1fr]">
        <UploadForm vendorId={vendorId} />
        <div className="space-y-6">
          {latest_result && (
            <SinceTheCheck result={latest_result} checks={checks} />
          )}
          <History checks={checks} />
        </div>
      </div>
    </div>
  );
}
