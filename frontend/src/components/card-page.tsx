import type { ReactNode } from "react";

import { BrandLink } from "@/components/brand-link";

/** A page with one small card, for people who are not in the app yet. */
export function CardPage({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center gap-8 px-6 py-16">
      <BrandLink href="/" />
      <div className="space-y-6 rounded-lg border bg-card p-6">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {children}
      </div>
    </main>
  );
}
