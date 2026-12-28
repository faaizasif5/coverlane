"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import type { Run } from "@/lib/api/checks";

import { StepList } from "./run/step-list";
import { useLiveRun } from "./run/use-live-run";

/** What the agent does right now. The page shows the rest as soon as there is something new. */
export function LiveSteps({
  loaded,
  isGuest,
}: {
  loaded: Run;
  isGuest: boolean;
}) {
  const router = useRouter();
  const { run, hasStream } = useLiveRun(loaded);
  const hasStopped = run.status !== "queued";
  const newSteps = run.steps.length - loaded.steps.length;

  useEffect(() => {
    if (hasStopped || newSteps > 0) router.refresh();
  }, [router, hasStopped, newSteps]);

  return (
    <section aria-labelledby="live-steps">
      {/* Also if the refresh above did not work. */}
      {(!hasStream || hasStopped) && <RefreshWhileChecking />}
      <Card>
        <CardHeader>
          <CardTitle id="live-steps">Working on this check</CardTitle>
        </CardHeader>
        <StepList run={run} isGuest={isGuest} />
      </Card>
    </section>
  );
}
