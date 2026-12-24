import { Pencil } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { LoadProblem } from "@/components/load-problem";
import { LoadingList } from "@/components/notice";
import { Page } from "@/components/page";
import { SampleNote } from "@/components/sample-note";
import { StandingBadge, standingOf } from "@/components/standing";
import { Button } from "@/components/ui/button";
import { getOrganization } from "@/lib/api/organization";
import { brand } from "@/lib/brand";
import { formatDate } from "@/lib/dates";

import { History } from "./history";
import { loadVendor } from "./load-vendor";
import { SamplePicker } from "./sample-picker";
import { SinceTheCheck } from "./since-the-check";
import { UploadForm } from "./upload-form";

export const metadata: Metadata = { title: `Vendor | ${brand.name}` };

const CRUMBS = [{ label: "Vendors", href: "/vendors" }];

export default function VendorPage({
  params,
}: PageProps<"/vendors/[vendorId]">) {
  return (
    <Suspense
      fallback={
        <Page crumbs={CRUMBS}>
          <LoadingList />
        </Page>
      }
    >
      <Vendor params={params} />
    </Suspense>
  );
}

async function Vendor({
  params,
}: Pick<PageProps<"/vendors/[vendorId]">, "params">) {
  const { vendorId } = await params;
  const [result, organization] = await Promise.all([
    loadVendor(vendorId),
    getOrganization(),
  ]);
  if (result.status !== "ok" || organization.status !== "ok") {
    return (
      <Page crumbs={CRUMBS}>
        <LoadProblem />
      </Page>
    );
  }
  // Guests of the demo cannot upload.
  const isGuest = organization.data.demo_ends_at !== null;

  const { name, contact_email, checks, latest_result } = result.data;
  return (
    <Page
      crumbs={CRUMBS}
      title={name}
      description={contact_email}
      actions={
        <Button variant="outline" asChild>
          <Link href={`/vendors/${vendorId}/edit`}>
            <Pencil aria-hidden />
            Edit vendor
          </Link>
        </Button>
      }
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
        <StandingBadge id={standingOf(result.data)} />
        {latest_result && (
          <p className="text-muted-foreground">
            From the check for {formatDate(latest_result.as_of)}
          </p>
        )}
        {latest_result?.sample && <SampleNote />}
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[21rem_minmax(0,1fr)]">
        <div className="min-w-0 space-y-6">
          {!isGuest && <UploadForm vendorId={vendorId} />}
          <SamplePicker vendorId={vendorId} isGuest={isGuest} />
        </div>
        <div className="min-w-0 space-y-6">
          {latest_result && (
            <SinceTheCheck result={latest_result} checks={checks} />
          )}
          <History checks={checks} isGuest={isGuest} />
        </div>
      </div>
    </Page>
  );
}
