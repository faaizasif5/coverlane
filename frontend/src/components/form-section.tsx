import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";

/** Explains a group of fields next to them, or above them if there is no room. */
export function FormSection({
  id,
  title,
  description,
  footer,
  children,
}: {
  /** Of the title. Use it as the form's `aria-labelledby`. */
  id: string;
  title: string;
  description: ReactNode;
  footer: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="grid gap-x-10 gap-y-4 lg:grid-cols-[18rem_minmax(0,36rem)]">
      <div className="space-y-1">
        <h2 id={id} className="font-semibold">
          {title}
        </h2>
        <div className="space-y-2 text-sm text-muted-foreground">
          {description}
        </div>
      </div>
      <Card>
        {/* Not "space-y", which also leaves room for an error that is not there. */}
        <div className="flex flex-col gap-5 p-5">{children}</div>
        <div className="flex flex-wrap items-center gap-3 rounded-b-lg border-t bg-muted/60 px-5 py-3">
          {footer}
        </div>
      </Card>
    </div>
  );
}
