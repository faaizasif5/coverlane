import { Pencil } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { cn } from "cn";

import { LoadProblem } from "@/components/load-problem";
import { ALL_VENDORS, Page } from "@/components/page";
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

const CRUMBS = [ALL_VENDORS];

export default async function VendorPage({
  params,
}: PageProps<"/vendors/[vendorId]">) {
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

  const { name, contact_email, checks, latest_result, uploads } = result.data;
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
          {latest_result && (
            <SinceTheCheck result={latest_result} checks={checks} />
          )}
          <History checks={checks} isGuest={isGuest} />
        </div>
        <div
          className={cn(
            "min-w-0 space-y-6",
            // On the left of a large screen, and first while it is the only thing to do.
            checks.length > 0 ? "lg:order-first" : "order-first",
          )}
        >
          {/* Someone's own vendors never get made-up certificates. */}
          {isGuest ? (
            <SamplePicker vendorId={vendorId} />
          ) : (
            // An API from before v0.11.1 does not count them.
            <UploadForm vendorId={vendorId} uploads={uploads ?? null} />
          )}
        </div>
      </div>
    </Page>
  );
}
