"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";

import { Loading, Notice } from "@/components/notice";
import { useApiStatus, wakeApi } from "@/lib/wake-api";

import { WAKING } from "./api-wake-up";

/**
 * Says that a page's data could not be loaded. The API may be asleep, so this waits for it and
 * then reloads the data once. If that does not help, something else is wrong.
 */
export function LoadProblem() {
  const router = useRouter();
  const status = useApiStatus();
  const [isReloading, startReload] = useTransition();
  const [hasWaited, setHasWaited] = useState(false);

  useEffect(() => {
    let isShown = true;
    void wakeApi({ isDown: true }).then((isReady) => {
      if (!isShown) return;
      if (isReady) startReload(() => router.refresh());
      setHasWaited(true);
    });
    return () => {
      isShown = false;
    };
  }, [router]);

  if (!hasWaited && status === "waking") {
    return (
      <div role="status">
        <Notice title="Waiting for your data">
          {WAKING} Your data then appears by itself.
        </Notice>
      </div>
    );
  }
  if (!hasWaited || isReloading) return <Loading />;
  return (
    <Notice title="This could not be loaded">
      Please reload the page in a moment.
    </Notice>
  );
}
