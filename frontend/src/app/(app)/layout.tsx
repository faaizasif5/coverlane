import Link from "next/link";
import { type ReactNode, Suspense } from "react";

import { signOut } from "@/app/sign-in/actions";
import { BrandLink } from "@/components/brand-link";
import { Button } from "@/components/ui/button";
import { getOrganization } from "@/lib/api/organization";

import { DemoBanner } from "./demo-banner";

export default function SignedInLayout({ children }: { children: ReactNode }) {
  return (
    // A page can ask for more room, for example to show a document next to its fields.
    <div className="[--page-width:64rem] has-data-wide:[--page-width:80rem]">
      <header className="border-b bg-card">
        <div className="mx-auto flex max-w-(--page-width) flex-wrap items-center justify-between gap-x-6 gap-y-2 px-6 py-3">
          <BrandLink href="/dashboard" />
          <div className="flex min-w-0 items-center gap-4">
            <Suspense>
              <OrganizationName />
            </Suspense>
            <Button variant="ghost" size="sm" asChild>
              <Link href="/settings">Settings</Link>
            </Button>
            <form action={signOut}>
              <Button type="submit" variant="outline" size="sm">
                Sign out
              </Button>
            </form>
          </div>
        </div>
      </header>
      <Suspense>
        <DemoBanner />
      </Suspense>
      <main className="mx-auto max-w-(--page-width) px-6 py-10">
        {children}
      </main>
    </div>
  );
}

async function OrganizationName() {
  const result = await getOrganization();
  if (result.status !== "ok") return null;
  return (
    <span className="truncate text-sm text-muted-foreground">
      {result.data.name}
    </span>
  );
}
