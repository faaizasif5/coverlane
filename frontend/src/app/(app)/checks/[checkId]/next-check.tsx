import { ArrowRight } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { needsPerson } from "@/components/check-status";
import { ShortTime } from "@/components/local-time";
import { Button } from "@/components/ui/button";
import type { Review } from "@/lib/api/checks";
import { getVendor, listVendors } from "@/lib/api/vendors";

/**
 * Leads on to a check that waits for a person: the newest of another vendor, or one of the same.
 * Without one, or without an answer, shows nothing.
 */
export async function NextCheck({ current }: { current: Review }) {
  const [vendor, all] = await Promise.all([
    getVendor(current.vendor.id),
    listVendors(),
  ]);
  const vendors = all.status === "ok" ? all.data.vendors : [];
  const other = vendors.find(
    ({ id, latest_check: check }) =>
      id !== current.vendor.id && check && needsPerson(check.status),
  );
  if (other?.latest_check) {
    return (
      <NextLink checkId={other.latest_check.id}>
        Review the next one: {other.name}
      </NextLink>
    );
  }
  const checks = vendor.status === "ok" ? vendor.data.checks : [];
  const same = checks.find(({ status }) => needsPerson(status));
  if (!same) return null;
  const isEarlier =
    Date.parse(same.created_at) < Date.parse(current.created_at);
  return (
    <NextLink checkId={same.id}>
      {/* The vendor's name alone would read like a link to this page. */}
      Review {isEarlier ? "an earlier" : "a newer"} check
      <ShortTime before=": " value={same.created_at} />
    </NextLink>
  );
}

function NextLink({
  checkId,
  children,
}: {
  checkId: string;
  children: ReactNode;
}) {
  return (
    <Button
      className="h-auto min-h-9 max-w-full py-1.5 whitespace-normal"
      asChild
    >
      <Link href={`/checks/${checkId}`}>
        <span className="min-w-0 wrap-anywhere">{children}</span>
        <ArrowRight aria-hidden />
      </Link>
    </Button>
  );
}
