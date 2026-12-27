import { Clock, TriangleAlert } from "lucide-react";
import { cn } from "cn";

import type { CheckInHistory, Result } from "@/lib/api/vendors";
import { withReadableDates } from "@/lib/dates";

/**
 * Says which policies have expired since the check, or will soon.
 * A check only describes the date it was made for, so its own result does not show this.
 */
export function SinceTheCheck({
  result,
  checks,
}: {
  result: Result;
  checks: CheckInHistory[];
}) {
  const check = checks.find(({ id }) => id === result.check_id);
  const known = new Set(check?.issues?.map(({ reason }) => reason));
  const reasons = result.reasons.filter((reason) => !known.has(reason));
  if (reasons.length === 0) return null;
  const isExpiring = result.standing === "expiring_soon";
  const Icon = isExpiring ? Clock : TriangleAlert;
  return (
    <section
      aria-labelledby="since-the-check"
      className={cn(
        "flex items-start gap-3 rounded-lg px-5 py-4 text-sm",
        isExpiring
          ? "bg-warning-tint text-warning-text"
          : "bg-destructive-tint text-destructive-text",
      )}
    >
      <Icon aria-hidden className="mt-0.5 size-4 shrink-0" />
      <div className="min-w-0">
        <h2 id="since-the-check" className="font-semibold">
          {isExpiring ? "Expiring soon" : "Expired since the check"}
        </h2>
        <ul className="mt-1 space-y-1">
          {reasons.map((reason) => (
            <li key={reason} className="break-words">
              {withReadableDates(reason)}
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
