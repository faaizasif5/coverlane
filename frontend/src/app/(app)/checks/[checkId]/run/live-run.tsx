"use client";

import {
  Check,
  ChevronRight,
  Circle,
  CircleCheck,
  Ellipsis,
  type LucideIcon,
  Pause,
  RotateCcw,
  X,
  Zap,
} from "lucide-react";
import Link from "next/link";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "cn";

import { Notice } from "@/components/notice";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { RetryButton } from "@/components/retry-button";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { Run } from "@/lib/api/checks";
import { explainFailure } from "@/lib/failure-reasons";
import { useHydrated } from "@/lib/use-hydrated";

import { FAULTS, hasRecovered } from "./faults";
import { formatLater, isFinished, listSteps, remaining } from "./steps";
import { useLiveRun } from "./use-live-run";

const PEOPLE = {
  coverlane: "Coverlane",
  you: "You",
  another_person: "Another person",
};

/** `children` stands next to the steps, below what a person can do now. */
export function LiveRun({
  loaded,
  isGuest,
  children,
}: {
  loaded: Run;
  isGuest: boolean;
  children?: ReactNode;
}) {
  const { run, hasStream } = useLiveRun(loaded);
  const [now, ...next] = remaining(run, isGuest);
  const failed = run.status === "failed";
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
      {!hasStream && !isFinished(run) && <RefreshWhileChecking />}
      <Card className="min-w-0">
        <ol aria-label="Steps" className="px-5 pt-5 text-sm">
          {listSteps(run, isGuest).map(({ action, by, at, label, msLater }) => (
            <Step
              // Two steps never have the same action and time.
              key={`${action} ${at}`}
              state={STATES[action] ?? "Done"}
              detail={
                <>
                  {PEOPLE[by]}, <Time value={at} />
                  {msLater !== null && `, ${formatLater(msLater)}`}
                </>
              }
            >
              {label}
            </Step>
          ))}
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
        <TechnicalDetails run={run} />
      </Card>
      <div className="min-w-0 space-y-6">
        {run.fault && hasRecovered(run) && (
          <Notice title="It recovered" icon={<CircleCheck />}>
            <p>{FAULTS[run.fault].recovered}</p>
            {run.fault === "lost_email_reply" && (
              <p className="mt-2">
                Messages from this check in the test inbox: {run.inbox_messages}
              </p>
            )}
          </Notice>
        )}
        <Action run={run} />
        {children}
      </div>
    </div>
  );
}

const STATES: Record<string, keyof typeof LOOKS> = {
  check_failed: "Failed",
  fault_happened: "Fault",
  run_continued: "Recovery",
};

/** Only the ones with a badge need a second look. The icon alone shows the others. */
const LOOKS = {
  Done: { icon: Check, marker: "border-teal bg-accent text-link" },
  Now: {
    icon: Ellipsis,
    marker: "border-primary bg-primary text-primary-foreground",
    badge: "default",
  },
  Next: { icon: Circle, marker: "border-dashed border-input text-transparent" },
  Failed: {
    icon: X,
    marker: "border-destructive bg-destructive-tint text-destructive-text",
    badge: "destructive",
  },
  Fault: {
    icon: Zap,
    marker: "border-warning bg-warning-tint text-warning-text",
    badge: "warning",
  },
  Recovery: {
    icon: RotateCcw,
    marker: "border-success bg-success-tint text-success-text",
    badge: "success",
  },
  Stopped: {
    icon: Pause,
    marker: "border-input bg-secondary text-muted-foreground",
    badge: "secondary",
  },
} satisfies Record<
  string,
  {
    icon: LucideIcon;
    marker: string;
    badge?: ComponentProps<typeof Badge>["variant"];
  }
>;

function Step({
  state,
  detail,
  children,
}: {
  state: keyof typeof LOOKS;
  detail?: ReactNode;
  children: ReactNode;
}) {
  const look = LOOKS[state];
  const Icon = look.icon;
  return (
    <li className="group relative flex gap-3.5 pb-6">
      {/* A line to the next step. */}
      <span
        aria-hidden
        className="absolute top-7 bottom-0 left-3 w-px bg-border group-last:hidden"
      />
      <span
        aria-hidden
        className={cn(
          "grid size-6 shrink-0 place-items-center rounded-full border",
          look.marker,
        )}
      >
        <Icon className="size-3.5" />
      </span>
      <div className="min-w-0 flex-1 pt-0.5">
        <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
          <p
            className={
              state === "Next" ? "text-muted-foreground" : "font-medium"
            }
          >
            {children}
          </p>
          {"badge" in look ? (
            <Badge variant={look.badge}>{state}</Badge>
          ) : (
            <span className="sr-only">{state}</span>
          )}
        </div>
        {detail && (
          <p className="mt-0.5 text-muted-foreground tabular-nums">{detail}</p>
        )}
      </div>
    </li>
  );
}

/** Everything that was recorded about the steps, also what the list leaves out. */
function TechnicalDetails({ run }: { run: Run }) {
  return (
    <details className="group/details border-t text-sm">
      <summary className="flex cursor-pointer list-none items-center gap-2 rounded-b-lg px-5 py-3 font-medium outline-none hover:bg-muted/60 focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset [&::-webkit-details-marker]:hidden">
        <ChevronRight
          aria-hidden
          className="size-4 text-muted-foreground group-open/details:rotate-90"
        />
        Technical details
      </summary>
      <Table aria-label="Technical details" className="border-t text-xs">
        <TableHeader>
          <TableRow>
            <TableHead>Event</TableHead>
            <TableHead>By</TableHead>
            <TableHead>Time (UTC)</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {run.steps.map(({ action, by, at }) => (
            <TableRow key={`${action} ${at}`}>
              <TableCell className="py-2 wrap-anywhere">{action}</TableCell>
              <TableCell className="py-2">{by}</TableCell>
              <TableCell className="py-2 tabular-nums">
                {new Date(at).toISOString().replace("T", " ").replace("Z", "")}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </details>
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
      <Notice
        title="This check stopped"
        action={run.can_retry && <RetryButton checkId={run.id} />}
      >
        {explainFailure(run)}
      </Notice>
    );
  }
  const task = {
    awaiting_confirmation: {
      title: "Your turn: compare the fields with the document",
      label: "Confirm the fields",
    },
    awaiting_approval: {
      title: "Your turn: read the email before it is sent",
      label: "Decide on the email",
    },
    queued: null,
    completed: null,
  }[run.status];
  return (
    task && (
      <Card className="space-y-4 border-teal p-5">
        <p className="text-sm font-semibold">{task.title}</p>
        <Button asChild>
          <Link href={`/checks/${run.id}`}>{task.label}</Link>
        </Button>
      </Card>
    )
  );
}
