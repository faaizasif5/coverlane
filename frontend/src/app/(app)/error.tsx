"use client";

import { Page } from "@/components/page";
import { Button } from "@/components/ui/button";

export default function ErrorPage({ retry }: { retry: () => void }) {
  return (
    <div role="alert">
      <Page
        title="This page could not be loaded"
        description="Please try again in a moment."
      >
        <Button onClick={() => retry()}>Try again</Button>
      </Page>
    </div>
  );
}
