import type { ReactNode } from "react";

import type { ApiProblem } from "@/lib/api/client";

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

/** Says why a page's data could not be loaded. */
export function LoadProblem({ problem }: { problem: ApiProblem }) {
  if (problem.status === "refused" && problem.code === "no_organization") {
    return (
      <Notice title="Your account has no organization">
        Ask the person who invited you to add you to theirs.
      </Notice>
    );
  }
  return (
    <Notice title="This could not be loaded">
      Please reload the page in a moment.
    </Notice>
  );
}

export function Loading() {
  return (
    <p role="status" className="text-muted-foreground">
      Loading…
    </p>
  );
}
