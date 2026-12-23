"use client";

import { useEffect } from "react";

import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";
import { useApiStatus, wakeApi } from "@/lib/wake-api";

/** Wakes the API when the page opens, and says so if that takes a while. */
export function ApiWakeUp() {
  const status = useApiStatus();
  useEffect(() => {
    void wakeApi();
  }, []);

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 text-sm text-muted-foreground">
      <p role="status" className="empty:hidden">
        {status === "waking" && WAKING}
        {status === "failed" &&
          `${brand.name} is not answering right now. Please try again later.`}
      </p>
      {status === "failed" && (
        <Button size="sm" variant="outline" onClick={() => void wakeApi()}>
          Try again
        </Button>
      )}
    </div>
  );
}

export const WAKING =
  "Waking up. This can take two minutes if nobody was here for a while.";
