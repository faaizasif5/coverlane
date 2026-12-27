"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { cn } from "cn";

import { CheckProgress } from "@/components/check-progress";
import { Initials } from "@/components/initials";
import { useKept } from "@/components/keep-typed";
import { SampleNote } from "@/components/sample-note";
import {
  StandingBadge,
  type StandingId,
  STANDINGS,
  standingOf,
} from "@/components/standing";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ListedVendor } from "@/lib/api/vendors";
import { withReadableDates } from "@/lib/dates";

import { SEARCH } from "./all-vendors-link";

const FILTERS: { id: StandingId | null; title: string }[] = [
  { id: null, title: "All" },
  ...STANDINGS,
];

export function VendorTable({ vendors }: { vendors: ListedVendor[] }) {
  // In the address, so that Overview can link to it. An unknown one shows all vendors.
  const wanted = useSearchParams().get("status");
  const status = STANDINGS.find(({ id }) => id === wanted)?.id ?? null;
  // Not in the address, because names would then end up in the logs of servers.
  const { value: query, change: setQuery } = useKept(SEARCH, () => "", {
    isWork: false,
  });

  const text = query.trim().toLowerCase();
  const found = vendors.filter(({ name, contact_email }) =>
    [name, contact_email].some((part) => part.toLowerCase().includes(text)),
  );
  const count = (id: StandingId | null) =>
    id === null
      ? found.length
      : found.filter((vendor) => standingOf(vendor) === id).length;
  const shown = found.filter(
    (vendor) => status === null || standingOf(vendor) === status,
  );

  function showStatus(id: StandingId | null) {
    window.history.replaceState(
      null,
      "",
      id ? `/vendors?status=${id}` : "/vendors",
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
        <div className="relative w-full sm:w-72">
          <Search
            aria-hidden
            className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground"
          />
          <Input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            aria-label="Search by name or email"
            placeholder="Search by name or email"
            autoComplete="off"
            className="pl-9"
          />
        </div>
        <p role="status" className="text-sm text-muted-foreground tabular-nums">
          {shown.length} of {vendors.length}{" "}
          {vendors.length === 1 ? "vendor" : "vendors"}
        </p>
      </div>
      <div role="group" aria-label="Status" className="flex flex-wrap gap-2">
        {FILTERS.map(({ id, title }) => (
          <button
            key={title}
            type="button"
            aria-pressed={status === id}
            onClick={() => showStatus(id)}
            className={cn(
              "inline-flex h-8 items-center gap-2 rounded-md border px-3 text-sm font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring",
              status === id
                ? "border-primary bg-primary text-primary-foreground"
                : "bg-card text-muted-foreground hover:bg-accent hover:text-accent-foreground",
            )}
          >
            {title}
            <span className="tabular-nums">{count(id)}</span>
          </button>
        ))}
      </div>
      {shown.length === 0 ? (
        <Card className="px-5 py-12 text-center">
          <h2 className="text-sm font-semibold">No vendors match</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Try another name or status.
          </p>
          <Button
            variant="outline"
            size="sm"
            className="mt-4"
            onClick={() => {
              setQuery("");
              showStatus(null);
            }}
          >
            Show all vendors
          </Button>
        </Card>
      ) : (
        <Card className="overflow-hidden">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Vendor</TableHead>
                <TableHead className="max-lg:hidden">Status</TableHead>
                <TableHead className="max-md:hidden">First issue</TableHead>
                <TableHead className="max-md:hidden">Latest check</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {shown.map((vendor) => (
                <Row key={vendor.id} vendor={vendor} />
              ))}
            </TableBody>
          </Table>
        </Card>
      )}
    </div>
  );
}

/** A narrow screen shows the other columns below the name. */
function Row({ vendor }: { vendor: ListedVendor }) {
  const { id, name, contact_email, latest_result, latest_check } = vendor;
  const [first, ...others] = latest_result?.reasons ?? [];
  const issue =
    first &&
    withReadableDates(first) +
      (others.length > 0 ? ` And ${others.length} more.` : "");
  const isDone =
    latest_check?.status === "completed" &&
    latest_check.id === latest_result?.check_id;
  const progress = isDone ? "Finished" : <CheckProgress vendor={vendor} />;
  return (
    // Lets a click anywhere in the row open the vendor.
    <TableRow className="relative hover:bg-muted/60">
      <TableCell>
        <div className="flex items-start gap-3">
          <Initials name={name} className="max-sm:hidden" />
          <div className="min-w-0">
            <Link
              href={`/vendors/${id}`}
              className="rounded-sm font-medium wrap-anywhere underline-offset-4 outline-none after:absolute after:inset-0 hover:underline focus-visible:ring-2 focus-visible:ring-ring"
            >
              {name}
            </Link>
            <p className="break-all text-muted-foreground">{contact_email}</p>
            {latest_result?.sample && <SampleNote />}
            <div className="mt-2 lg:hidden">
              <StandingBadge id={standingOf(vendor)} />
            </div>
            <div className="mt-2 space-y-2 text-muted-foreground md:hidden">
              {issue && <p className="wrap-anywhere">{issue}</p>}
              {!isDone && progress}
            </div>
          </div>
        </div>
      </TableCell>
      <TableCell className="whitespace-nowrap max-lg:hidden">
        <StandingBadge id={standingOf(vendor)} />
      </TableCell>
      <TableCell className="max-w-72 wrap-anywhere text-muted-foreground max-md:hidden">
        {/* The status next to it says "please review". */}
        {issue ?? (latest_result ? "None" : "Not known yet")}
      </TableCell>
      <TableCell className="text-muted-foreground max-md:hidden">
        {progress}
      </TableCell>
    </TableRow>
  );
}
