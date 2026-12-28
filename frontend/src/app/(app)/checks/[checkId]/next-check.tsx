import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { needsPerson } from "@/components/check-status";
import { Button } from "@/components/ui/button";
import { getVendor, listVendors } from "@/lib/api/vendors";

/**
 * Leads on to a check that waits for a person: one of the same vendor, or the newest of another.
 * Without one, or without an answer, shows nothing.
 */
export async function NextCheck({ vendorId }: { vendorId: string }) {
  const [vendor, all] = await Promise.all([getVendor(vendorId), listVendors()]);
  const waiting = [
    ...(vendor.status === "ok"
      ? vendor.data.checks.map((check) => ({ check, name: vendor.data.name }))
      : []),
    ...(all.status === "ok"
      ? all.data.vendors.flatMap(({ latest_check: check, name }) =>
          check ? [{ check, name }] : [],
        )
      : []),
  ];
  const next = waiting.find(({ check }) => needsPerson(check.status));
  if (!next) return null;
  return (
    <Button className="max-w-full" asChild>
      <Link href={`/checks/${next.check.id}`}>
        <span className="truncate">Review the next one: {next.name}</span>
        <ArrowRight aria-hidden />
      </Link>
    </Button>
  );
}
