import Link from "next/link";
import { cn } from "cn";

import { CheckStatus, OpenCheck } from "@/components/check-status";
import { LocalTime } from "@/components/local-time";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { RetryButton } from "@/components/retry-button";
import { SampleNote } from "@/components/sample-note";
import { StandingBadge } from "@/components/standing";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import type { CheckInHistory } from "@/lib/api/vendors";
import { formatDate, withReadableDates } from "@/lib/dates";
import { explainFailure } from "@/lib/failure-reasons";
import { listRules } from "@/lib/rules";

export function History({
  checks,
  isGuest,
}: {
  checks: CheckInHistory[];
  isGuest: boolean;
}) {
  return (
    <section aria-labelledby="checks">
      {checks.some(({ status }) => status === "queued") && (
        <RefreshWhileChecking />
      )}
      <Card>
        <CardHeader>
          <CardTitle id="checks">Checks</CardTitle>
        </CardHeader>
        {checks.length === 0 ? (
          <p className="px-5 py-10 text-center text-sm text-muted-foreground">
            {isGuest
              ? "Pick a sample to start the first check."
              : "Upload a certificate to start the first check."}
          </p>
        ) : (
          <ol aria-label="Newest first" className="px-5 pt-5">
            {checks.map((check, index) => (
              <li key={check.id} className="group relative flex gap-4 pb-7">
                {/* A line from each check to the one before it. */}
                <span
                  aria-hidden
                  className="absolute top-4 bottom-0 left-[5px] w-px bg-border group-last:hidden"
                />
                <span
                  aria-hidden
                  className={cn(
                    "relative mt-1.5 size-[11px] shrink-0 rounded-full border-2 bg-card",
                    index === 0 ? "border-teal bg-teal" : "border-input",
                  )}
                />
                <div className="min-w-0 flex-1 space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
                    <div>
                      <Link
                        href={`/checks/${check.id}`}
                        className="rounded-sm font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring"
                      >
                        Coverage on {formatDate(check.as_of)}
                      </Link>
                      <LocalTime
                        label={check.sample ? "Started" : "Uploaded"}
                        value={check.created_at}
                      />
                      {check.sample && <SampleNote />}
                    </div>
                    {/* Announces the newest check's progress to screen readers. */}
                    <div className="flex flex-wrap items-center gap-3">
                      <div role={index === 0 ? "status" : undefined}>
                        <CheckStatus status={check.status} />
                      </div>
                      <OpenCheck
                        check={check}
                        about={`Coverage on ${formatDate(check.as_of)}`}
                      />
                    </div>
                  </div>
                  {check.status === "failed" && <Failure check={check} />}
                  {check.issues && <Issues issues={check.issues} />}
                  {check.changes && <Changes changes={check.changes} />}
                </div>
              </li>
            ))}
          </ol>
        )}
      </Card>
    </section>
  );
}

function Failure({ check }: { check: CheckInHistory }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 text-sm">
      <p>{explainFailure(check)}</p>
      {check.can_retry && <RetryButton checkId={check.id} />}
    </div>
  );
}

function Issues({ issues }: { issues: NonNullable<CheckInHistory["issues"]> }) {
  if (issues.length === 0) return <StandingBadge id="no_issues_found" />;
  return (
    <div className="text-sm">
      <p className="font-medium text-destructive-text">
        {issues.length} {issues.length === 1 ? "issue" : "issues"} found
      </p>
      <ul className="mt-1.5 space-y-1.5">
        {issues.map(({ rule, reason }) => (
          <li
            key={rule}
            className="border-l-2 border-destructive/40 pl-3 break-words"
          >
            {withReadableDates(reason)}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Changes({
  changes,
}: {
  changes: NonNullable<CheckInHistory["changes"]>;
}) {
  const {
    since_as_of,
    requirements_changed,
    fixed,
    still_open,
    new: added,
  } = changes;
  const parts = [
    { label: "fixed", rules: fixed, color: "text-success-text" },
    { label: "still open", rules: still_open, color: "text-warning-text" },
    { label: "new", rules: added, color: "text-destructive-text" },
  ].filter(({ rules }) => rules.length > 0);
  if (parts.length === 0) return null;
  return (
    <div className="rounded-md bg-muted px-4 py-3 text-sm">
      {/* The date matters too: a policy can be in force on one and not on the other. */}
      <p className="text-muted-foreground">
        Compared with the check for {formatDate(since_as_of)}
        {requirements_changed &&
          ". Your requirements changed in between, which can also change the issues."}
      </p>
      <dl className="mt-2 space-y-1">
        {parts.map(({ label, rules, color }) => (
          <div key={label} className="flex flex-wrap gap-x-3">
            <dt className={`font-semibold ${color}`}>
              {rules.length} {label}
            </dt>
            <dd>{listRules(rules)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
