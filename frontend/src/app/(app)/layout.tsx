import { type ReactNode, Suspense } from "react";

import { signOut } from "@/app/sign-in/actions";
import { BrandLink } from "@/components/brand-link";
import { Button } from "@/components/ui/button";
import { getOrganization } from "@/lib/api/organization";

export default function SignedInLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <header className="border-b bg-card">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-6 py-3">
          <BrandLink href="/dashboard" />
          <div className="flex min-w-0 items-center gap-4">
            <Suspense>
              <OrganizationName />
            </Suspense>
            <form action={signOut}>
              <Button type="submit" variant="outline" size="sm">
                Sign out
              </Button>
            </form>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-6 py-10">{children}</main>
    </>
  );
}

async function OrganizationName() {
  const result = await getOrganization();
  if (result.status !== "found") return null;
  return (
    <span className="truncate text-sm text-muted-foreground">
      {result.organization.name}
    </span>
  );
}
