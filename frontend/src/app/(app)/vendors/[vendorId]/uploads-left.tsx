"use client";

import type { Uploads } from "@/lib/api/vendors";
import { useHydrated } from "@/lib/use-hydrated";

/** Counted by the API, for all vendors together. */
export function UploadsLeft({ limit, left, again_at }: Uploads) {
  // The server does not know the user's time zone.
  const hydrated = useHydrated();
  if (left > 0) {
    return (
      <p className="text-sm text-muted-foreground tabular-nums">
        {left} of {limit} {limit === 1 ? "upload" : "uploads"} left today
      </p>
    );
  }
  return (
    <p className="rounded-md bg-warning-tint px-3 py-2 text-sm font-medium text-warning-text">
      You have used all of today’s uploads ({limit}).{" "}
      {hydrated && (
        <>
          You can upload again from{" "}
          <time dateTime={again_at}>
            {new Date(again_at).toLocaleString("en-US", {
              month: "short",
              day: "numeric",
              hour: "numeric",
              minute: "2-digit",
            })}
          </time>
          .
        </>
      )}
    </p>
  );
}
