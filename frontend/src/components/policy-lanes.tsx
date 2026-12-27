import type { CSSProperties } from "react";
import { cn } from "cn";

import { scaleFor } from "@/lib/coverage";
import { formatDate } from "@/lib/dates";
import { SAMPLE_DAY, SAMPLE_POLICIES } from "@/lib/sample-policies";

const position = scaleFor([
  SAMPLE_DAY,
  ...SAMPLE_POLICIES.flatMap(({ from, until }) => [from, until]),
]);
const DAY = position(SAMPLE_DAY);

/**
 * The sample's policies as bars from edge to edge, one of which ends before the work starts.
 * It needs a forest background. As a picture, it has no names and nothing to read out.
 */
export function PolicyLanes({ isPicture = false }: { isPicture?: boolean }) {
  return (
    <div
      aria-hidden={isPicture || undefined}
      className="@container overflow-hidden"
    >
      <div className="relative pt-10 pb-7 @2xl:pt-12 @2xl:pb-10">
        <ul className={isPicture ? "space-y-1.5 @md:space-y-2" : "space-y-2"}>
          {SAMPLE_POLICIES.map((policy) => (
            <Lane key={policy.name} {...policy} isPicture={isPicture} />
          ))}
        </ul>
        {/* The ring cuts the bars, because white on them would not be visible. */}
        <div
          className="absolute inset-y-0 w-0.5 origin-top bg-foreground ring-3 ring-background motion-safe:animate-draw-day"
          style={{ left: `${DAY}%` }}
        />
        <p
          className="absolute top-2 -translate-x-full pr-3 text-sm font-semibold whitespace-nowrap @2xl:top-3 @2xl:translate-x-0 @2xl:pr-0 @2xl:pl-4 @2xl:text-base"
          style={{ left: `${DAY}%` }}
        >
          Work starts {formatDate(SAMPLE_DAY)}
        </p>
      </div>
    </div>
  );
}

function Lane({
  name,
  from,
  until,
  isPicture,
}: {
  name: string;
  from: string;
  until: string;
  isPicture: boolean;
}) {
  const [start, end] = [position(from), position(until)];
  const isExpired = until < SAMPLE_DAY;
  const places = {
    "--start": `${start}%`,
    "--end": `${end}%`,
    "--day": `${DAY}%`,
    "--before-start": `${100 - start}%`,
    // The text of an expired policy spans its bar and the gap. This is the bar's part of it.
    "--bar-part": `${((end - start) / (DAY - start)) * 100}%`,
  } as CSSProperties;
  return (
    <li className="relative" style={places}>
      {!isPicture && (
        // Above its bar on a phone, and beside or on it if there is room.
        <p
          className={cn(
            "relative z-10 mb-1 flex w-fit gap-x-2 bg-background px-5 text-sm sm:px-8 @2xl:absolute @2xl:inset-y-0 @2xl:mb-0 @2xl:items-center @2xl:bg-transparent @2xl:text-base",
            isExpired
              ? "@2xl:left-(--start) @2xl:w-[calc(var(--day)-var(--start))] @2xl:gap-0 @2xl:px-0"
              : "@2xl:right-(--before-start) @2xl:pr-4 @2xl:pl-0",
          )}
        >
          <span
            className={cn(
              "font-semibold whitespace-nowrap",
              isExpired &&
                "@2xl:w-(--bar-part) @2xl:shrink-0 @2xl:pr-4 @2xl:text-right",
            )}
          >
            {name}
          </span>
          <span
            className={cn(
              "whitespace-nowrap",
              isExpired
                ? "font-semibold text-gap-text motion-safe:animate-open-gap @2xl:flex-1 @2xl:text-center @2xl:first-letter:uppercase"
                : "text-muted-foreground",
            )}
          >
            {isExpired ? "expired" : "until"} {formatDate(until)}
          </span>
        </p>
      )}
      <div
        aria-hidden
        className={cn(
          "relative bg-lane",
          isPicture ? "h-5 @md:h-10" : "h-8 @2xl:h-13",
        )}
      >
        <div
          className={cn(
            "absolute inset-y-0 right-[calc(100%-var(--end))] left-(--start)",
            isExpired ? "bg-lane-past" : "bg-lane-now",
          )}
        />
        {isExpired && (
          <div className="absolute inset-y-0 right-[calc(100%-var(--day))] left-(--end) border-2 border-dashed border-gap bg-[repeating-linear-gradient(135deg,transparent_0_10px,--alpha(var(--gap)/14%)_10px_20px)] motion-safe:animate-open-gap" />
        )}
      </div>
    </li>
  );
}
