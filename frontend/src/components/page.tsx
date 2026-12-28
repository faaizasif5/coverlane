import { ArrowLeft, ChevronRight } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { cn } from "cn";

import { Button } from "@/components/ui/button";

export interface Crumb {
  label: string;
  href: string;
  /** What the button to it says, if not "Back to" and its label. */
  back?: string;
}

export const ALL_VENDORS: Crumb = {
  label: "Vendors",
  href: "/vendors",
  back: "All vendors",
};

/** The frame of a page inside the app: where it is, its title and what can be done with it. */
export function Page({
  crumbs = [],
  title,
  description,
  actions,
  isWide = false,
  children,
}: {
  /** The pages above this one. A button leads to the last of them. */
  crumbs?: Crumb[];
  title?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  /** Takes the whole width, for example to show a document next to its fields. */
  isWide?: boolean;
  children: ReactNode;
}) {
  const parent = crumbs.at(-1);
  return (
    <div
      data-wide={isWide || undefined}
      className={cn(
        "mx-auto space-y-6 px-4 py-6 sm:px-6 lg:px-8 lg:py-8",
        isWide ? "max-w-[110rem]" : "max-w-6xl",
      )}
    >
      <header className="space-y-3">
        {parent && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <Button variant="outline" size="sm" className="max-w-full" asChild>
              <Link href={parent.href}>
                <ArrowLeft aria-hidden />
                <span className="truncate">
                  {parent.back ?? `Back to ${parent.label}`}
                </span>
              </Link>
            </Button>
            {/* A single one would only repeat the button. */}
            {crumbs.length > 1 && <Breadcrumbs crumbs={crumbs} />}
          </div>
        )}
        {(title || actions) && (
          <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-4">
            <div className="min-w-0 space-y-1">
              {title && (
                <h1 className="text-2xl font-semibold tracking-tight break-words">
                  {title}
                </h1>
              )}
              {description && (
                <div className="text-sm break-words text-muted-foreground">
                  {description}
                </div>
              )}
            </div>
            {actions && (
              <div className="flex flex-wrap items-center gap-2">{actions}</div>
            )}
          </div>
        )}
      </header>
      {children}
    </div>
  );
}

function Breadcrumbs({ crumbs }: { crumbs: Crumb[] }) {
  return (
    <nav aria-label="Breadcrumb">
      <ol className="flex flex-wrap items-center gap-1 text-sm">
        {crumbs.map(({ label, href }, index) => (
          <li key={href} className="flex min-w-0 items-center gap-1">
            {index > 0 && (
              <ChevronRight
                aria-hidden
                className="size-3.5 shrink-0 text-muted-foreground"
              />
            )}
            <Link
              href={href}
              className="min-w-0 rounded-sm wrap-anywhere text-muted-foreground underline-offset-4 outline-none hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring"
            >
              {label}
            </Link>
          </li>
        ))}
      </ol>
    </nav>
  );
}
