import type { ReactNode } from "react";

export function Notice({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-lg border bg-card p-6">
      <h2 className="font-medium">{title}</h2>
      <div className="mt-1 text-muted-foreground">{children}</div>
    </section>
  );
}

export function Loading() {
  return (
    <p role="status" className="text-muted-foreground">
      Loading…
    </p>
  );
}
