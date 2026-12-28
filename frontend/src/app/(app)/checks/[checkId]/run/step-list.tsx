"use client";

import {
  Check,
  Circle,
  Ellipsis,
  type LucideIcon,
  Pause,
  RotateCcw,
  X,
  Zap,
} from "lucide-react";
import type { ComponentProps, ReactNode } from "react";
import { cn } from "cn";

import { Badge } from "@/components/ui/badge";
import type { Run } from "@/lib/api/checks";
import { useHydrated } from "@/lib/use-hydrated";

import { formatLater, listSteps, remaining } from "./steps";

const PEOPLE = {
  coverlane: "Coverlane",
  you: "You",
  another_person: "Another person",
};

/** What was done, what happens now, and what is left. */
export function StepList({ run, isGuest }: { run: Run; isGuest: boolean }) {
  const [now, ...next] = remaining(run, isGuest);
  const failed = run.status === "failed";
  return (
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

/** In the user's own time zone, which the server does not know. */
export function Time({ value }: { value: string }) {
  const hydrated = useHydrated();
  if (!hydrated) return null;
  return (
    <time
      dateTime={value}
      // For comparing it with the logs of the servers.
      title={new Date(value)
        .toISOString()
        .replace("T", " ")
        .replace("Z", " UTC")}
    >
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
