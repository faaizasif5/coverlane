import { cn } from "cn";

export interface PolicyDates {
  name: string;
  /** Dates such as 2027-06-30, or null if the certificate does not state them. */
  from: string | null;
  until: string | null;
}

/** Shows a certificate's policies against one day. The text says everything that the bars do. */
export function CoverageTimeline({
  policies,
  day,
  dayLabel,
}: {
  policies: PolicyDates[];
  day: string;
  dayLabel: string;
}) {
  const position = scaleFor(policies, day);
  const line = position(day);
  return (
    <div className="@container">
      <div className="relative pt-9">
        <ul className="space-y-4">
          {policies.map(({ name, from, until }) => (
            <li
              key={name}
              className="@max-lg:space-y-1.5 @lg:grid @lg:grid-cols-[15rem_1fr] @lg:items-center"
            >
              <p className="relative z-10 w-fit bg-card pr-2 text-sm @lg:pr-4">
                <span className="font-medium @lg:block">{name}</span>{" "}
                <Summary from={from} until={until} day={day} />
              </p>
              <div aria-hidden className="relative h-3.5 @lg:h-5">
                {from && until && from <= until && (
                  <Bar
                    from={position(from)}
                    until={position(until)}
                    line={line}
                    isInForce={from <= day && day <= until}
                  />
                )}
              </div>
            </li>
          ))}
        </ul>
        {/* Spans the bars, which stand next to their names if there is room. */}
        <div className="pointer-events-none absolute inset-y-0 right-0 left-0 @lg:left-60">
          <div
            className="absolute inset-y-0 border-l-2 border-foreground"
            style={{ left: `${line}%` }}
          >
            <p
              className={cn(
                "absolute top-0 text-sm font-medium whitespace-nowrap",
                line < 50 ? "left-2" : "right-2",
              )}
            >
              {dayLabel} {formatDay(day)}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

function Summary({
  from,
  until,
  day,
}: Pick<PolicyDates, "from" | "until"> & { day: string }) {
  if (!from && !until) {
    return (
      <span className="text-muted-foreground">no dates on the certificate</span>
    );
  }
  const problem =
    until && until < day
      ? `expired ${formatDay(until)}`
      : from && from > day
        ? `starts ${formatDay(from)}`
        : null;
  if (problem) {
    return <span className="font-medium text-destructive-text">{problem}</span>;
  }
  return (
    <span className="text-muted-foreground">
      {until
        ? `until ${formatDay(until)}${from ? "" : ", no effective date on the certificate"}`
        : "no expiry date on the certificate"}
    </span>
  );
}

/** Its gap to the day is dashed. All positions are in percent. */
function Bar({
  from,
  until,
  line,
  isInForce,
}: {
  from: number;
  until: number;
  line: number;
  isInForce: boolean;
}) {
  const [gapFrom, gapUntil] = until < line ? [until, line] : [line, from];
  return (
    <>
      <div
        className={`absolute inset-y-0 rounded-sm ${isInForce ? "bg-primary" : "bg-muted-foreground/45"}`}
        style={{ left: `${from}%`, width: `${until - from}%` }}
      />
      {!isInForce && (
        <div
          className="absolute inset-y-0 rounded-sm border-2 border-dashed border-destructive"
          style={{ left: `${gapFrom}%`, width: `${gapUntil - gapFrom}%` }}
        />
      )}
    </>
  );
}

/** Returns where a day lies, in percent, with some room on both sides. */
function scaleFor(policies: PolicyDates[], day: string) {
  const days = policies
    .flatMap(({ from, until }) =>
      from && until && from <= until ? [from, until] : [],
    )
    .concat(day)
    .map((each) => Date.parse(each));
  const first = Math.min(...days);
  const length = Math.max(...days) - first || 1;
  return (each: string) => 3 + ((Date.parse(each) - first) / length) * 94;
}

function formatDay(day: string): string {
  return new Date(day).toLocaleDateString("en-US", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}
