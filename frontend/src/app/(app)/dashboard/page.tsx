import type { Metadata } from "next";
import { Suspense } from "react";

import { getOrganization } from "@/lib/api/organization";
import { brand } from "@/lib/brand";

export const metadata: Metadata = { title: `Dashboard | ${brand.name}` };

export default function DashboardPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Dashboard</h1>
      <Suspense
        fallback={
          <p role="status" className="text-muted-foreground">
            Loading…
          </p>
        }
      >
        <DashboardContent />
      </Suspense>
    </div>
  );
}

async function DashboardContent() {
  const { status } = await getOrganization();
  switch (status) {
    case "found":
      return (
        <Notice title="No vendors yet">
          Adding vendors and checking their certificates comes next.
        </Notice>
      );
    case "none":
      return (
        <Notice title="Your account has no organization">
          Ask the person who invited you to add you to theirs.
        </Notice>
      );
    case "unavailable":
      return (
        <Notice title="Your organization could not be loaded">
          Please reload the page in a moment.
        </Notice>
      );
  }
}

function Notice({ title, children }: { title: string; children: string }) {
  return (
    <section className="rounded-lg border bg-card p-6">
      <h2 className="font-medium">{title}</h2>
      <p className="mt-1 text-muted-foreground">{children}</p>
    </section>
  );
}
