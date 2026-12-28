import { Check, Circle, Ellipsis, type LucideIcon, Pause } from "lucide-react";
import { cn } from "cn";

import type { Review } from "@/lib/api/checks";

import { resultOf } from "./findings";

interface Stage {
  name: string;
  isDone: boolean;
  /** What was done, or what happens now. */
  note: string | undefined;
}

/** Where a check is, from the upload to its result. */
export function Stages({ review }: { review: Review }) {
  const stages = stagesOf(review);
  const current = stages.findIndex(({ isDone }) => !isDone);
  return (
    <ol
      aria-label="Stages of this check"
      className="grid grid-cols-4 rounded-lg border bg-card text-xs sm:divide-x sm:text-sm"
    >
      {stages.map(({ name, note, isDone }, index) => {
        const isCurrent = index === current;
        const look = isDone
          ? LOOKS.done
          : !isCurrent
            ? LOOKS.next
            : review.status === "failed"
              ? LOOKS.stopped
              : LOOKS.now;
        return (
          <li
            key={name}
            aria-current={isCurrent ? "step" : undefined}
            className="flex min-w-0 gap-3 px-1 py-2.5 max-sm:flex-col max-sm:items-center max-sm:gap-1 max-sm:text-center sm:px-4 sm:py-3"
          >
            <span
              aria-hidden
              className={cn(
                "grid size-5 shrink-0 place-items-center rounded-full border",
                look.marker,
              )}
            >
              <look.icon className="size-3" />
            </span>
            <div className="min-w-0">
              <p
                className={
                  isDone || isCurrent ? "font-medium" : "text-muted-foreground"
                }
              >
                {name}
                <span className="sr-only">, {look.label}</span>
              </p>
              {(isDone || isCurrent) && note && (
                // A phone has no room for it, and the work right below says the same.
                <p className="text-muted-foreground max-sm:hidden">{note}</p>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

const LOOKS = {
  done: {
    label: "done",
    icon: Check,
    marker: "border-teal bg-accent text-link",
  },
  now: {
    label: "now",
    icon: Ellipsis,
    marker: "border-primary bg-primary text-primary-foreground",
  },
  stopped: {
    label: "stopped",
    icon: Pause,
    marker: "border-input bg-secondary text-muted-foreground",
  },
  next: {
    label: "next",
    icon: Circle,
    marker: "border-dashed border-input text-transparent",
  },
} satisfies Record<string, { label: string; icon: LucideIcon; marker: string }>;

function stagesOf({ status, fields, confirmed_at, findings }: Review): Stage[] {
  const found = fields.filter(({ status }) => status === "found").length;
  const corrected = fields.filter(
    ({ value, confirmed_value }) => value !== confirmed_value,
  ).length;
  const isRead = fields.length > 0;
  const isCompared = findings.length > 0;
  return [
    {
      name: "Read",
      isDone: isRead,
      note: isRead
        ? `${found} of ${fields.length} fields read clearly`
        : undefined,
    },
    {
      name: "You confirm",
      isDone: confirmed_at !== null,
      note: confirmed_at
        ? corrected > 0
          ? `${corrected} ${corrected === 1 ? "value" : "values"} corrected`
          : "Nothing corrected"
        : status === "awaiting_confirmation"
          ? "Compare them with the certificate"
          : undefined,
    },
    {
      name: "Compare",
      isDone: isCompared,
      note: isCompared
        ? `Checked against ${findings.length} requirements`
        : undefined,
    },
    {
      name: "Result",
      isDone: status === "completed",
      note: isCompared
        ? status === "awaiting_approval"
          ? `${resultOf(findings)}. Decide on the email.`
          : resultOf(findings)
        : undefined,
    },
  ];
}
