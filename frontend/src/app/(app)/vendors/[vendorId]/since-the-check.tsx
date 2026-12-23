import type { CheckInHistory, Result } from "@/lib/api/vendors";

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
  return (
    <section
      aria-labelledby="since-the-check"
      className="rounded-lg border bg-card px-5 py-4 text-sm"
    >
      <h2 id="since-the-check" className="font-medium">
        {result.standing === "expiring_soon"
          ? "Expiring soon"
          : "Expired since the check"}
      </h2>
      <ul className="mt-1 space-y-1 text-muted-foreground">
        {reasons.map((reason) => (
          <li key={reason} className="break-words">
            {reason}
          </li>
        ))}
      </ul>
    </section>
  );
}
