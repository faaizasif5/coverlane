import type { ReactNode } from "react";

import { BrandLink } from "@/components/brand-link";
import { PolicyLanes } from "@/components/policy-lanes";
import { Footer, HEADING } from "@/components/public-page";
import { brand } from "@/lib/brand";

/** A page with one thing to do, for people who are not in the app yet. */
export function SplitPage({
  title,
  description,
  children,
}: {
  title: string;
  description?: string | undefined;
  children: ReactNode;
}) {
  return (
    <div className="grid min-h-dvh max-lg:grid-rows-[auto_1fr] lg:grid-cols-2">
      <header
        data-on-forest
        className="flex min-w-0 flex-col justify-between bg-background text-foreground"
      >
        <div className="flex h-16 items-center px-5 sm:px-8 lg:h-24 lg:px-12">
          <BrandLink href="/" isOnDark />
        </div>
        <PolicyLanes isPicture />
        <div className="space-y-4 px-12 pt-6 pb-14 max-lg:hidden">
          <p className={`${HEADING} max-w-[14ch] text-4xl xl:text-5xl`}>
            {brand.tagline}
          </p>
          <p className="max-w-[36ch] text-muted-foreground">
            Three of these policies run past the first day of work. One does
            not.
          </p>
        </div>
      </header>
      <div className="flex min-w-0 flex-col bg-card">
        <main className="grid flex-1 justify-items-center px-5 py-10 text-pretty sm:px-8 lg:items-center">
          <div className="w-full max-w-sm space-y-6">
            <div className="space-y-2">
              <h1 className={`${HEADING} text-3xl sm:text-4xl`}>{title}</h1>
              {description && (
                <p className="text-muted-foreground">{description}</p>
              )}
            </div>
            {children}
          </div>
        </main>
        <Footer className="px-5 sm:px-8" />
      </div>
    </div>
  );
}
