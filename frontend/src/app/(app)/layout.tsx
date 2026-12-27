import { LogOut } from "lucide-react";
import { type ReactNode, Suspense } from "react";

import { signOut } from "@/app/sign-in/actions";
import { Initials } from "@/components/initials";
import { KeepTyped } from "@/components/keep-typed";
import { getOrganization } from "@/lib/api/organization";

import { PhoneMenu, Sidebar } from "./app-nav";
import { DemoBanner } from "./demo-banner";

export default function SignedInLayout({ children }: { children: ReactNode }) {
  return (
    <KeepTyped>
      <a
        href="#content"
        className="sr-only z-50 rounded-md bg-card px-4 py-2 text-sm font-medium shadow-md outline-none focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:ring-2 focus:ring-ring"
      >
        Skip to content
      </a>
      <div className="md:flex">
        <Sidebar account={<Account />} />
        <PhoneMenu account={<Account />} />
        <div className="min-w-0 flex-1">
          <Suspense>
            <DemoBanner />
          </Suspense>
          <main id="content" tabIndex={-1} className="outline-none">
            {children}
          </main>
        </div>
      </div>
    </KeepTyped>
  );
}

function Account() {
  return (
    <div className="space-y-1">
      <Suspense>
        <Company />
      </Suspense>
      <form action={signOut}>
        <button
          type="submit"
          title="Sign out"
          className="flex h-9 w-full items-center gap-3 rounded-md px-3 text-sm font-medium text-sidebar-muted transition-colors outline-none hover:bg-sidebar-accent/60 hover:text-sidebar-foreground focus-visible:ring-2 focus-visible:ring-white"
        >
          <LogOut aria-hidden className="size-4 shrink-0" />
          <span className="rail:sr-only">Sign out</span>
        </button>
      </form>
    </div>
  );
}

async function Company() {
  const result = await getOrganization();
  if (result.status !== "ok") return null;
  const { name, demo_ends_at } = result.data;
  return (
    <div className="flex items-center gap-3 px-1 py-2" title={name}>
      <Initials name={name} className="size-8" />
      <div className="min-w-0 text-sm rail:sr-only">
        <p className="truncate font-medium">{name}</p>
        {demo_ends_at && (
          <p className="text-xs text-sidebar-muted">Demo workspace</p>
        )}
      </div>
    </div>
  );
}
