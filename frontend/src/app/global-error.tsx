"use client";

import { BrandLink } from "@/components/brand-link";
import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";

import { inter } from "./font";
import "./globals.css";

/** Replaces the whole page after a crash outside the app, so it brings its own frame. */
export default function GlobalError({ retry }: { retry: () => void }) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="min-h-dvh font-sans antialiased">
        <title>{`Not loaded | ${brand.name}`}</title>
        <header
          data-on-forest
          className="flex h-16 items-center bg-background px-5 text-foreground sm:px-8"
        >
          <BrandLink href="/" isOnDark />
        </header>
        <main className="mx-auto max-w-lg space-y-6 px-5 py-16 sm:px-8 sm:py-24">
          <div role="alert" className="space-y-2">
            <h1 className="text-3xl font-semibold tracking-tight">
              This page could not be loaded
            </h1>
            <p className="text-muted-foreground">
              Please check your connection and try again in a moment.
            </p>
          </div>
          <Button size="xl" onClick={() => retry()}>
            Try again
          </Button>
        </main>
      </body>
    </html>
  );
}
