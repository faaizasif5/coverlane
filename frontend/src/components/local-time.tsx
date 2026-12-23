"use client";

import { useHydrated } from "@/lib/use-hydrated";

/** Shows when something happened, in the user's own time zone. */
export function LocalTime({ label, value }: { label: string; value: string }) {
  const hydrated = useHydrated();
  return (
    <p className="min-h-5 text-sm text-muted-foreground">
      {hydrated && (
        <>
          {label}{" "}
          <time dateTime={value}>
            {new Date(value).toLocaleString("en-US", {
              dateStyle: "medium",
              timeStyle: "short",
            })}
          </time>
        </>
      )}
    </p>
  );
}
