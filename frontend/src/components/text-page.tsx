import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";

import { HEADING, PublicPage } from "@/components/public-page";

/** A page outside the app that is only there to be read. */
export function TextPage({
  title,
  intro,
  lastChanged,
  children,
}: {
  title: string;
  intro: string;
  /** Such as "December 28, 2026". */
  lastChanged: string;
  children: ReactNode;
}) {
  return (
    <PublicPage className="mx-auto w-full max-w-2xl space-y-10 px-5 py-12 sm:px-8 sm:py-16">
      <div className="space-y-3">
        <h1 className={`${HEADING} text-4xl sm:text-5xl`}>{title}</h1>
        <p className="text-muted-foreground sm:text-lg">{intro}</p>
      </div>
      {children}
      <p className="text-sm text-muted-foreground">
        Last changed on {lastChanged}.
      </p>
    </PublicPage>
  );
}

export function TextSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold">{title}</h2>
      {children}
    </section>
  );
}

export function TextLink(props: ComponentProps<typeof Link>) {
  return (
    <Link
      className="font-medium text-link underline-offset-4 hover:underline"
      {...props}
    />
  );
}
