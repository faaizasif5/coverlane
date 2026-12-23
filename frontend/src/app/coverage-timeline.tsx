const WORK_STARTS = "2026-12-01";
const FIRST_DAY = "2025-02-01";
const LAST_DAY = "2027-10-31";

// The dates on the sample certificate with the expired policy.
const POLICIES = [
  { name: "General liability", from: "2025-03-01", until: "2026-02-28" },
  { name: "Auto liability", from: "2026-09-15", until: "2027-09-14" },
  { name: "Workers’ compensation", from: "2026-08-01", until: "2027-07-31" },
  { name: "Umbrella", from: "2026-07-01", until: "2027-06-30" },
];

/** Shows one certificate's policies against the day that work starts. */
export function CoverageTimeline() {
  const start = position(WORK_STARTS);
  return (
    <figure className="rounded-lg border bg-card px-5 pt-5 pb-6 sm:px-8 sm:pt-7 sm:pb-8">
      <figcaption className="max-w-prose text-muted-foreground">
        One certificate from the demo. Three policies run past the first day of
        work. General liability ended nine months before it.
      </figcaption>
      <div className="relative mt-6 pt-9">
        <ul className="space-y-4">
          {POLICIES.map(({ name, from, until }) => {
            const hasGap = until < WORK_STARTS;
            const left = position(from);
            const right = position(until);
            return (
              <li
                key={name}
                className="max-sm:space-y-1.5 sm:grid sm:grid-cols-[15rem_1fr] sm:items-center"
              >
                <p className="relative z-10 w-fit bg-card pr-2 text-sm sm:pr-4">
                  <span className="font-medium sm:block">{name}</span>{" "}
                  <span
                    className={
                      hasGap
                        ? "font-medium text-destructive"
                        : "text-muted-foreground"
                    }
                  >
                    {hasGap ? "expired" : "until"} {formatDay(until)}
                  </span>
                </p>
                <div aria-hidden className="relative h-3.5 sm:h-5">
                  <div
                    className={`absolute inset-y-0 rounded-sm ${hasGap ? "bg-muted-foreground/45" : "bg-primary"}`}
                    style={{ left: `${left}%`, width: `${right - left}%` }}
                  />
                  {hasGap && (
                    <div
                      className="absolute inset-y-0 rounded-sm border-2 border-dashed border-destructive"
                      style={{ left: `${right}%`, width: `${start - right}%` }}
                    />
                  )}
                </div>
              </li>
            );
          })}
        </ul>
        {/* Spans the bars, which stand next to their names if there is room. */}
        <div className="pointer-events-none absolute inset-y-0 right-0 left-0 sm:left-60">
          <div
            className="absolute inset-y-0 border-l-2 border-foreground"
            style={{ left: `${start}%` }}
          >
            <p className="absolute top-0 right-2 text-sm font-medium whitespace-nowrap">
              Work starts {formatDay(WORK_STARTS)}
            </p>
          </div>
        </div>
      </div>
    </figure>
  );
}

/** Where a day lies between the first and the last one, in percent. */
function position(day: string): number {
  const first = Date.parse(FIRST_DAY);
  return ((Date.parse(day) - first) / (Date.parse(LAST_DAY) - first)) * 100;
}

function formatDay(day: string): string {
  return new Date(day).toLocaleDateString("en-US", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}
