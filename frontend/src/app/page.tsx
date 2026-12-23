import Image from "next/image";
import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";

import { openDemo } from "@/app/demo-ended/actions";
import { ApiStatus } from "@/components/api-status";
import { DemoButton } from "@/components/demo-button";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";
import { isDemoEnabled } from "@/lib/demo";

export default async function HomePage() {
  // The status must be read on each visit, not once at build time.
  await connection();

  return (
    <main className="mx-auto flex min-h-dvh max-w-2xl flex-col justify-center gap-10 px-6 py-16">
      <header className="flex items-center gap-3">
        <Image src={brand.logo} alt="" width={36} height={36} priority />
        <span className="text-xl font-semibold tracking-tight">
          {brand.name}
        </span>
      </header>

      <div className="space-y-4">
        <h1 className="text-4xl font-semibold tracking-tight text-balance sm:text-5xl">
          {brand.tagline}
        </h1>
        <p className="text-lg text-muted-foreground">
          This app is in development.
        </p>
        <div className="flex flex-wrap items-start gap-3">
          {isDemoEnabled() && (
            <DemoButton open={openDemo}>Try the demo</DemoButton>
          )}
          <Button
            asChild
            size="lg"
            variant={isDemoEnabled() ? "outline" : "default"}
          >
            <Link href="/sign-in">Sign in</Link>
          </Button>
        </div>
        {isDemoEnabled() && (
          <p className="text-sm text-muted-foreground">
            The demo needs no account and uses made-up certificates.
          </p>
        )}
      </div>

      <section
        aria-labelledby="status-heading"
        className="flex items-center justify-between gap-4 rounded-lg border bg-card p-5"
      >
        <h2 id="status-heading" className="font-medium">
          API and database
        </h2>
        <Suspense fallback={<Badge variant="secondary">Checking…</Badge>}>
          <ApiStatus />
        </Suspense>
      </section>
    </main>
  );
}
