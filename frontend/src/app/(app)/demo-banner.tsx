import Link from "next/link";

import { LocalTime } from "@/components/local-time";
import { getOrganization } from "@/lib/api/organization";

export async function DemoBanner() {
  const result = await getOrganization();
  if (result.status !== "ok" || !result.data.demo_ends_at) return null;
  return (
    <aside aria-label="Demo" className="border-b bg-muted text-sm">
      <div className="mx-auto flex max-w-(--page-width) flex-wrap items-center justify-between gap-x-6 gap-y-1 px-6 py-2">
        <div className="flex flex-wrap items-center gap-x-2">
          <p>
            <strong className="font-medium">Demo workspace.</strong> Synthetic
            data. Deleted after 24 hours.
          </p>
          <LocalTime label="Ends" value={result.data.demo_ends_at} />
        </div>
        <Link
          href="/sign-in"
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          Sign in to check your own
        </Link>
      </div>
    </aside>
  );
}
