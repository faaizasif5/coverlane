import { LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";

/** Says what is going on, or what to do if there is nothing to show yet. */
export function Notice({
  title,
  icon,
  action,
  children,
}: {
  title: string;
  icon?: ReactNode;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <Card className="flex items-start gap-4 p-5">
      {icon && (
        <div
          aria-hidden
          className="grid size-9 shrink-0 place-items-center rounded-md bg-accent text-teal [&_svg]:size-4.5"
        >
          {icon}
        </div>
      )}
      <section className="min-w-0">
        <h2 className="text-sm font-semibold">{title}</h2>
        <div className="mt-1 text-sm text-muted-foreground">{children}</div>
        {action && <div className="mt-4">{action}</div>}
      </section>
    </Card>
  );
}

export function Loading() {
  return (
    <p
      role="status"
      className="flex items-center gap-2 text-sm text-muted-foreground"
    >
      <LoaderCircle aria-hidden className="size-4 motion-safe:animate-spin" />
      Loading…
    </p>
  );
}

/** Holds the place of a list while it loads. */
export function LoadingList() {
  return (
    <div role="status">
      <span className="sr-only">Loading…</span>
      <Card aria-hidden className="divide-y">
        {[0, 1, 2].map((row) => (
          <div key={row} className="flex items-center gap-4 px-5 py-4">
            <div className="size-9 rounded-md bg-muted motion-safe:animate-pulse" />
            <div className="flex-1 space-y-2">
              <div className="h-3 w-2/5 rounded-sm bg-muted motion-safe:animate-pulse" />
              <div className="h-3 w-3/5 rounded-sm bg-muted motion-safe:animate-pulse" />
            </div>
          </div>
        ))}
      </Card>
    </div>
  );
}
