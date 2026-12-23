"use client";

import { Button } from "@/components/ui/button";

export default function ErrorPage({ retry }: { retry: () => void }) {
  return (
    <div role="alert" className="space-y-4">
      <h1 className="text-2xl font-semibold tracking-tight">
        This page could not be loaded
      </h1>
      <p className="text-muted-foreground">Please try again in a moment.</p>
      <Button onClick={() => retry()}>Try again</Button>
    </div>
  );
}
