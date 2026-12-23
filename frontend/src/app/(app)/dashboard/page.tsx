import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { CheckStatus } from "@/components/check-status";
import { Loading, LoadProblem, Notice } from "@/components/notice";
import { Button } from "@/components/ui/button";
import { listVendors } from "@/lib/api/vendors";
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
        <VendorList />
      </Suspense>
    </div>
  );
}

async function VendorList() {
  const result = await listVendors();
  if (result.status !== "ok") return <LoadProblem problem={result} />;

  const { vendors } = result.data;
  if (vendors.length === 0) {
    return (
      <Notice title="No vendors yet">
        Add a subcontractor, then upload their insurance certificate.
      </Notice>
    );
  }
  return (
    <ul className="divide-y rounded-lg border bg-card">
      {vendors.map(({ id, name, contact_email, latest_check }) => (
        <li
          key={id}
          className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-4"
        >
          <div className="min-w-0">
            <Link
              href={`/vendors/${id}`}
              className="font-medium break-words text-primary underline-offset-4 hover:underline"
            >
              {name}
            </Link>
            <p className="text-sm break-words text-muted-foreground">
              {contact_email}
            </p>
          </div>
          {latest_check ? (
            <CheckStatus status={latest_check.status} />
          ) : (
            <span className="text-sm text-muted-foreground">
              No certificate yet
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}
