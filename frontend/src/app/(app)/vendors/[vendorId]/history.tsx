import Link from "next/link";

import { CheckStatus } from "@/components/check-status";
import { LocalTime } from "@/components/local-time";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { RetryButton } from "@/components/retry-button";
import { SampleNote } from "@/components/sample-note";
import type { CheckInHistory } from "@/lib/api/vendors";
import { formatDate } from "@/lib/dates";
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
    <section aria-labelledby="checks" className="space-y-3">
      <h2 id="checks" className="font-medium">
        Checks
      </h2>
      {checks.some(({ status }) => status === "queued") && (
        <RefreshWhileChecking />
      )}
      {checks.length === 0 ? (
        <p className="text-muted-foreground">
          {isGuest
            ? "Pick a sample to start the first check."
            : "Upload a certificate to start the first check."}
        </p>
      ) : (
        <ul className="divide-y rounded-lg border bg-card">
          {checks.map((check, index) => (
            <li key={check.id} className="space-y-3 px-5 py-4">
              <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2">
                <div>
                  <Link
                    href={`/checks/${check.id}`}
                    className="text-primary underline-offset-4 hover:underline"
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
                <div role={index === 0 ? "status" : undefined}>
                  <CheckStatus status={check.status} />
                </div>
              </div>
              {check.status === "failed" && <Failure check={check} />}
              {check.issues && <Issues issues={check.issues} />}
              {check.changes && <Changes changes={check.changes} />}
            </li>
          ))}
        </ul>
      )}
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
  if (issues.length === 0) {
    return <p className="text-sm">No issues found, please review</p>;
  }
  return (
    <div className="text-sm">
      <p>
        {issues.length} {issues.length === 1 ? "issue" : "issues"} found
      </p>
      <ul className="mt-1 list-disc space-y-1 pl-5 text-muted-foreground">
        {issues.map(({ rule, reason }) => (
          <li key={rule} className="break-words">
            {reason}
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
    { label: "fixed", rules: fixed },
    { label: "still open", rules: still_open },
    { label: "new", rules: added },
  ].filter(({ rules }) => rules.length > 0);
  if (parts.length === 0) return null;
  return (
    <div className="rounded-md bg-muted px-4 py-3 text-sm">
      {/* The date matters too: a policy can be in force on one and not on the other. */}
      <p>
        Compared with the check for {formatDate(since_as_of)}
        {requirements_changed &&
          ". Your requirements changed in between, which can also change the issues."}
      </p>
      <dl className="mt-1 space-y-1">
        {parts.map(({ label, rules }) => (
          <div key={label} className="flex flex-wrap gap-x-2">
            <dt className="font-medium">
              {rules.length} {label}
            </dt>
            <dd className="text-muted-foreground">{listRules(rules)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
