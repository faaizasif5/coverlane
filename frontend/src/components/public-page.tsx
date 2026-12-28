import { Archivo } from "next/font/google";
import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "cn";

import { BrandLink } from "@/components/brand-link";
import { Button } from "@/components/ui/button";
import { hasAccount } from "@/lib/session";

const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"] });

/** For headings outside the app. Give it a size too. */
export const HEADING = `${archivo.className} [font-stretch:112%] font-semibold tracking-tight text-balance`;

/** As wide as the content of a public page can get. */
export const WIDTH = "mx-auto w-full max-w-6xl px-5 sm:px-8";

/** The frame of the pages that people read before they are in the app. */
export async function PublicPage({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className="flex min-h-dvh flex-col">
      <header data-on-forest className="bg-background text-foreground">
        <div
          className={cn(WIDTH, "flex h-16 items-center justify-between gap-4")}
        >
          <BrandLink href="/" isOnDark />
          <Button asChild variant="outline" className="bg-transparent">
            {(await hasAccount()) ? (
              <Link href="/dashboard">Open the app</Link>
            ) : (
              <Link href="/sign-in">Sign in</Link>
            )}
          </Button>
        </div>
      </header>
      <main className={cn("flex-1 text-pretty", className)}>{children}</main>
      <Footer className={WIDTH} />
    </div>
  );
}

/** Every page outside the app has it, because it says what this site is not. */
export function Footer({ className }: { className?: string }) {
  return (
    <footer className="border-t bg-card">
      <div
        className={cn(
          "flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-6 text-sm text-muted-foreground",
          className,
        )}
      >
        <p>An early version. Not insurance or legal advice.</p>
        <div className="flex gap-6">
          <FooterLink href="/terms">Terms</FooterLink>
          <FooterLink href="/privacy">Privacy</FooterLink>
        </div>
      </div>
    </footer>
  );
}

function FooterLink({ href, children }: { href: string; children: string }) {
  return (
    <Link
      href={href}
      className="rounded-sm font-medium text-link underline-offset-4 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring"
    >
      {children}
    </Link>
  );
}
