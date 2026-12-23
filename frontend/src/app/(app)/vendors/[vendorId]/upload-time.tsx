"use client";

import { useHydrated } from "@/lib/use-hydrated";

/** Shows when a certificate was uploaded, in the user's own time zone. */
export function UploadTime({ value }: { value: string }) {
  const hydrated = useHydrated();
  return (
    <p className="min-h-5 text-sm text-muted-foreground">
      {hydrated && (
        <>
          Uploaded{" "}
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
