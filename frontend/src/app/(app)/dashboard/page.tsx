import { ChevronRight, Plus, Users } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { CheckProgress } from "@/components/check-progress";
import { Initials } from "@/components/initials";
import { LoadProblem } from "@/components/load-problem";
import { LoadingList, Notice } from "@/components/notice";
import { Page } from "@/components/page";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { SampleNote } from "@/components/sample-note";
import { STANDINGS, standingOf } from "@/components/standing";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { isChecking, type ListedVendor, listVendors } from "@/lib/api/vendors";
import { brand } from "@/lib/brand";
import { withReadableDates } from "@/lib/dates";

import { AllVendorsLink } from "../vendors/all-vendors-link";

export const metadata: Metadata = { title: `Overview | ${brand.name}` };

export default function DashboardPage() {
  return (
    <Page
      title="Overview"
      description="Where your subcontractors’ insurance stands today."
      actions={
        <Button asChild>
          <Link href="/vendors/new">
            <Plus aria-hidden />
            Add vendor
          </Link>
        </Button>
      }
    >
      <Suspense fallback={<LoadingList />}>
        <Vendors />
      </Suspense>
    </Page>
  );
}

async function Vendors() {
  const result = await listVendors();
  if (result.status !== "ok") return <LoadProblem />;

  const { vendors } = result.data;
  if (vendors.length === 0) {
    return (
      <Notice title="No vendors yet" icon={<Users />}>
        Add a subcontractor, then upload their insurance certificate.
      </Notice>
    );
  }
  const groups = STANDINGS.map((standing) => ({
    ...standing,
    vendors: vendors.filter((vendor) => standingOf(vendor) === standing.id),
  }));
  return (
    <div className="space-y-8">
      {vendors.some(isChecking) && <RefreshWhileChecking />}
      <Summary total={vendors.length} groups={groups} />
      {groups.map((group) => (
        <VendorGroup key={group.id} {...group} />
      ))}
    </div>
  );
}

type Group = (typeof STANDINGS)[number] & { vendors: ListedVendor[] };

/** Each number leads to the vendors that it counts. */
function Summary({ total, groups }: { total: number; groups: Group[] }) {
  const numbers = [
    { href: "/vendors", label: "Vendors", count: total, icon: Users },
    ...groups.map(({ id, title, vendors, icon }) => ({
      href: `/vendors?status=${id}`,
      label: title,
      count: vendors.length,
      icon,
    })),
  ];
  return (
    <section aria-label="Summary">
      <Card className="overflow-hidden">
        {/* The gaps show the color behind them as lines, however many fit in a row. */}
        <ul className="grid grid-cols-2 gap-px bg-border lg:grid-cols-5">
          {numbers.map(({ href, label, count, icon: Icon }) => (
            <li key={href} className="bg-card max-lg:first:col-span-2">
              <AllVendorsLink
                href={href}
                className="block h-full px-5 py-4 transition-colors outline-none hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
              >
                <span className="block text-2xl font-semibold tracking-tight tabular-nums">
                  {count}
                </span>{" "}
                <span className="mt-1 flex items-start gap-1.5 text-sm text-muted-foreground">
                  <Icon aria-hidden className="mt-0.5 size-4 shrink-0" />
                  {label}
                </span>
              </AllVendorsLink>
            </li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

const ICON_COLORS: Record<Group["id"], string> = {
  issues_found: "text-destructive",
  expiring_soon: "text-warning",
  no_issues_found: "text-teal",
  not_checked: "text-muted-foreground",
};

function VendorGroup({ id, title, icon: Icon, vendors }: Group) {
  if (vendors.length === 0) return null;
  return (
    <section aria-labelledby={id} className="space-y-3">
      <div className="flex items-center gap-2">
        <Icon aria-hidden className={`size-4 ${ICON_COLORS[id]}`} />
        <h2 id={id} className="text-sm font-semibold">
          {title} ({vendors.length})
        </h2>
      </div>
      <Card>
        <ul className="divide-y">
          {vendors.map((vendor) => (
            <li
              key={vendor.id}
              className="relative flex items-center gap-4 px-4 py-3.5 transition-colors first:rounded-t-lg last:rounded-b-lg hover:bg-muted/60 sm:px-5"
            >
              <Initials name={vendor.name} className="max-sm:hidden" />
              <div className="flex min-w-0 flex-1 flex-wrap items-center justify-between gap-x-6 gap-y-2">
                <div className="min-w-0">
                  <Link
                    href={`/vendors/${vendor.id}`}
                    // Makes the whole row clickable.
                    className="rounded-sm font-medium break-words underline-offset-4 outline-none after:absolute after:inset-0 hover:underline focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    {vendor.name}
                  </Link>
                  <Reasons reasons={vendor.latest_result?.reasons ?? []} />
                  {vendor.latest_result?.sample && <SampleNote />}
                </div>
                <CheckProgress vendor={vendor} />
              </div>
              <ChevronRight
                aria-hidden
                className="size-4 shrink-0 text-muted-foreground"
              />
            </li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

function Reasons({ reasons: [first, ...others] }: { reasons: string[] }) {
  if (!first) return null;
  return (
    <p className="text-sm break-words text-muted-foreground">
      {withReadableDates(first)}
      {others.length > 0 && ` And ${others.length} more.`}
    </p>
  );
}
