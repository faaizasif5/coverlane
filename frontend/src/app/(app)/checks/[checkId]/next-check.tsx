import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { needsPerson } from "@/components/check-status";
import { Button } from "@/components/ui/button";
import { listVendors } from "@/lib/api/vendors";

/** Leads on to a check that waits for a person. Without one, or without an answer, shows nothing. */
export async function NextCheck() {
  const result = await listVendors();
  if (result.status !== "ok") return null;
  const next = result.data.vendors.find(
    ({ latest_check }) => latest_check && needsPerson(latest_check.status),
  );
  if (!next?.latest_check) return null;
  return (
    <Button className="max-w-full" asChild>
      <Link href={`/checks/${next.latest_check.id}`}>
        <span className="truncate">Review the next one: {next.name}</span>
        <ArrowRight aria-hidden />
      </Link>
    </Button>
  );
}
