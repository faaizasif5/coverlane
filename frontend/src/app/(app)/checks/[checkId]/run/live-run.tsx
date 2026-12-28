"use client";

import { ChevronRight, CircleCheck } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Notice } from "@/components/notice";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { RetryButton } from "@/components/retry-button";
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

import { FAULTS, hasRecovered } from "./faults";
import { StepList } from "./step-list";
import { isFinished } from "./steps";
import { useLiveRun } from "./use-live-run";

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
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
      {!hasStream && !isFinished(run) && <RefreshWhileChecking />}
      <Card className="min-w-0">
        <StepList run={run} isGuest={isGuest} />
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
