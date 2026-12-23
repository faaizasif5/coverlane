import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { CheckStatus } from "@/components/check-status";
import { LocalTime } from "@/components/local-time";
import { Loading, LoadProblem } from "@/components/notice";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { RetryButton } from "@/components/retry-button";
import { Button } from "@/components/ui/button";
import type { Check } from "@/lib/api/vendors";
import { brand } from "@/lib/brand";
import { formatDate } from "@/lib/dates";
import { explainFailure } from "@/lib/failure-reasons";

import { loadVendor } from "./load-vendor";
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

  const { name, contact_email, checks } = result.data;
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
        <Checks checks={checks} />
      </div>
    </div>
  );
}

function Checks({ checks }: { checks: Check[] }) {
  return (
    <section aria-labelledby="checks" className="space-y-3">
      <h2 id="checks" className="font-medium">
        Checks
      </h2>
      {checks.some(({ status }) => status === "queued") && (
        <RefreshWhileChecking />
      )}
      {checks.length === 0 ? (
        <p className="text-muted-foreground">
          Upload a certificate to start the first check.
        </p>
      ) : (
        <ul className="divide-y rounded-lg border bg-card">
          {checks.map((check, index) => (
            <li key={check.id} className="space-y-2 px-5 py-4">
              <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
                <div>
                  <Link
                    href={`/checks/${check.id}`}
                    className="text-primary underline-offset-4 hover:underline"
                  >
                    Coverage on {formatDate(check.as_of)}
                  </Link>
                  <LocalTime label="Uploaded" value={check.created_at} />
                </div>
                {/* Announces the newest check's progress to screen readers. */}
                <div role={index === 0 ? "status" : undefined}>
                  <CheckStatus status={check.status} />
                </div>
              </div>
              {check.status === "failed" && <Failure check={check} />}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function Failure({ check }: { check: Check }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 text-sm">
      <p>{explainFailure(check.failure_reason)}</p>
      {check.can_retry && <RetryButton checkId={check.id} />}
    </div>
  );
}
