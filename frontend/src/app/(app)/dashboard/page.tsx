import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { CheckStatus } from "@/components/check-status";
import { LoadProblem } from "@/components/load-problem";
import { Loading, Notice } from "@/components/notice";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { SampleNote } from "@/components/sample-note";
import { Button } from "@/components/ui/button";
import { type ListedVendor, listVendors } from "@/lib/api/vendors";
import { brand } from "@/lib/brand";

export const metadata: Metadata = { title: `Vendors | ${brand.name}` };

export default function DashboardPage() {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold tracking-tight">Vendors</h1>
        <Button asChild>
          <Link href="/vendors/new">Add vendor</Link>
        </Button>
      </div>
      <Suspense fallback={<Loading />}>
        <Vendors />
      </Suspense>
    </div>
  );
}

// The most urgent first.
const GROUPS = [
  { standing: "issues_found", title: "Issues found" },
  { standing: "expiring_soon", title: "Expiring soon" },
  { standing: "no_issues_found", title: "No issues found, please review" },
  { standing: undefined, title: "Not checked yet" },
] as const;

async function Vendors() {
  const result = await listVendors();
  if (result.status !== "ok") return <LoadProblem />;

  const { vendors } = result.data;
  if (vendors.length === 0) {
    return (
      <Notice title="No vendors yet">
        Add a subcontractor, then upload their insurance certificate.
      </Notice>
    );
  }
  return (
    <div className="space-y-8">
      {vendors.some(
        ({ latest_check }) => latest_check?.status === "queued",
      ) && <RefreshWhileChecking />}
      {GROUPS.map(({ standing, title }) => (
        <VendorGroup
          key={title}
          id={standing ?? "not_checked"}
          title={title}
          vendors={vendors.filter(
            ({ latest_result }) => latest_result?.standing === standing,
          )}
        />
      ))}
    </div>
  );
}

function VendorGroup({
  id,
  title,
  vendors,
}: {
  id: string;
  title: string;
  vendors: ListedVendor[];
}) {
  if (vendors.length === 0) return null;
  return (
    <section aria-labelledby={id} className="space-y-3">
      <h2 id={id} className="font-medium">
        {title} ({vendors.length})
      </h2>
      <ul className="divide-y rounded-lg border bg-card">
        {vendors.map((vendor) => (
          <li
            key={vendor.id}
            className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-4"
          >
            <div className="min-w-0">
              <Link
                href={`/vendors/${vendor.id}`}
                className="font-medium break-words text-primary underline-offset-4 hover:underline"
              >
                {vendor.name}
              </Link>
              <Reasons reasons={vendor.latest_result?.reasons ?? []} />
              {vendor.latest_result?.sample && <SampleNote />}
            </div>
            <Progress vendor={vendor} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function Reasons({ reasons: [first, ...others] }: { reasons: string[] }) {
  if (!first) return null;
  return (
    <p className="text-sm break-words text-muted-foreground">
      {first}
      {others.length > 0 && ` And ${others.length} more.`}
    </p>
  );
}

/** What happens now, unless the newest check has finished and is the one shown. */
function Progress({ vendor }: { vendor: ListedVendor }) {
  const { latest_check: check, latest_result: result } = vendor;
  if (!check) {
    return (
      <span className="text-sm text-muted-foreground">No certificate yet</span>
    );
  }
  const isNewer = result !== null && result.check_id !== check.id;
  if (!isNewer && check.status === "completed") return null;
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      {isNewer && (
        <span className="text-muted-foreground">New certificate:</span>
      )}
      <CheckStatus status={check.status} />
    </div>
  );
}
