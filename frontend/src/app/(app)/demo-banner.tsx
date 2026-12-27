import { FlaskConical } from "lucide-react";
import Link from "next/link";

import { LocalTime } from "@/components/local-time";
import { getOrganization } from "@/lib/api/organization";

export async function DemoBanner() {
  const result = await getOrganization();
  if (result.status !== "ok" || !result.data.demo_ends_at) return null;
  return (
    <aside
      aria-label="Demo"
      // On a phone, two lines with small text.
      className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 border-b bg-accent px-4 py-2 text-sm max-sm:text-xs sm:px-6 lg:px-8 max-sm:[&_p]:min-h-0 max-sm:[&_p]:text-xs"
    >
      <div className="flex flex-wrap items-center gap-x-2 max-sm:contents">
        <FlaskConical
          aria-hidden
          className="size-4 shrink-0 text-teal max-sm:hidden"
        />
        <p>
          <strong className="font-semibold">Demo workspace.</strong> Synthetic
          data. Deleted after 24 hours.
        </p>
        <LocalTime label="Ends" value={result.data.demo_ends_at} />
      </div>
      <Link
        href="/sign-in"
        className="font-medium text-link underline-offset-4 hover:underline"
      >
        Sign in to check your own
      </Link>
    </aside>
  );
}
