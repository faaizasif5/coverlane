"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { Notice } from "@/components/notice";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { RetryButton } from "@/components/retry-button";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { Run } from "@/lib/api/checks";
import { explainFailure } from "@/lib/failure-reasons";
import { useHydrated } from "@/lib/use-hydrated";

import { FAULTS, hasRecovered } from "./faults";
import { describe, isFinished, remaining } from "./steps";
import { useLiveRun } from "./use-live-run";

const PEOPLE = {
  coverlane: "Coverlane",
  you: "You",
  another_person: "Another person",
};

export function LiveRun({ loaded }: { loaded: Run }) {
  const { run, hasStream } = useLiveRun(loaded);
  const [now, ...next] = remaining(run);
  const failed = run.status === "failed";
  return (
    <div className="space-y-6">
      {!hasStream && !isFinished(run) && <RefreshWhileChecking />}
      <ol
        aria-label="Steps"
        className="divide-y rounded-lg border bg-card text-sm"
      >
        {run.steps.map(({ action, by, at }) => {
          const label = describe(action, run);
          if (!label) return null;
          return (
            <Step
              // Two steps never have the same action and time.
              key={`${action} ${at}`}
              state={STATES[action] ?? "Done"}
              detail={
                <>
                  {PEOPLE[by]}, <Time value={at} />
                </>
              }
            >
              {label}
            </Step>
          );
        })}
        {now && (
          <Step state={failed ? "Stopped" : "Now"}>
            {/* Announces each new step to screen readers. */}
            <span role="status">{now}</span>
          </Step>
        )}
        {next.map((label) => (
          <Step key={label} state="Next">
            {label}
          </Step>
        ))}
      </ol>
      {run.fault && hasRecovered(run) && (
        <Notice title="It recovered">
          <p>{FAULTS[run.fault].recovered}</p>
          {run.fault === "lost_email_reply" && (
            <p>
              Messages from this check in the test inbox: {run.inbox_messages}
            </p>
          )}
        </Notice>
      )}
      <Action run={run} />
    </div>
  );
}

const STATES: Record<string, keyof typeof VARIANTS> = {
  check_failed: "Failed",
  fault_happened: "Fault",
};

const VARIANTS = {
  Done: "outline",
  Now: "default",
  Next: "secondary",
  Failed: "destructive",
  Fault: "destructive",
  Stopped: "secondary",
} as const;

function Step({
  state,
  detail,
  children,
}: {
  state: keyof typeof VARIANTS;
  detail?: ReactNode;
  children: ReactNode;
}) {
  return (
    <li className="flex items-start gap-3 px-5 py-3">
      <Badge variant={VARIANTS[state]} className="mt-px w-16">
        {state}
      </Badge>
      <div className="min-w-0 flex-1 sm:flex sm:justify-between sm:gap-6">
        <p className={state === "Next" ? "text-muted-foreground" : undefined}>
          {children}
        </p>
        {detail && (
          <p className="shrink-0 text-muted-foreground tabular-nums">
            {detail}
          </p>
        )}
      </div>
    </li>
  );
}

/** In the user's own time zone, which the server does not know. */
function Time({ value }: { value: string }) {
  const hydrated = useHydrated();
  if (!hydrated) return null;
  return (
    <time dateTime={value}>
      {new Date(value).toLocaleString("en-US", {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
        second: "2-digit",
      })}
    </time>
  );
}

function Action({ run }: { run: Run }) {
  if (run.status === "failed") {
    return (
      <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <p>{explainFailure(run)}</p>
        {run.can_retry && <RetryButton checkId={run.id} />}
      </div>
    );
  }
  const label = {
    awaiting_confirmation: "Confirm the fields",
    awaiting_approval: "Decide on the email",
    queued: null,
    completed: null,
  }[run.status];
  return (
    label && (
      <Button asChild>
        <Link href={`/checks/${run.id}`}>{label}</Link>
      </Button>
    )
  );
}
