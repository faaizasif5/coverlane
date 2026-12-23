import { useEffect, useState } from "react";

import type { Run } from "@/lib/api/checks";

import { isFinished } from "./steps";

/**
 * Follows a run while the page is visible (ADR 17).
 * If there is no stream, the page has to refresh itself.
 */
export function useLiveRun(loaded: Run): { run: Run; hasStream: boolean } {
  const [streamed, setStreamed] = useState(loaded);
  const [hasStream, setHasStream] = useState(true);
  // Steps are only ever added, so the longer list is the newer one.
  const run = streamed.steps.length > loaded.steps.length ? streamed : loaded;
  const finished = isFinished(run);

  useEffect(() => {
    if (finished) return;
    let source: EventSource | undefined;

    function close() {
      source?.close();
      source = undefined;
    }
    function followWhileVisible() {
      if (document.hidden) return close();
      if (source) return;
      const opened = new EventSource(`/checks/${loaded.id}/run/events`);
      source = opened;
      opened.onmessage = ({ data }: MessageEvent<string>) => {
        setStreamed(JSON.parse(data) as Run);
        setHasStream(true);
      };
      opened.onerror = () => {
        // Otherwise the browser is already connecting again.
        if (opened.readyState !== EventSource.CLOSED) return;
        source = undefined;
        setHasStream(false);
      };
    }

    followWhileVisible();
    document.addEventListener("visibilitychange", followWhileVisible);
    return () => {
      document.removeEventListener("visibilitychange", followWhileVisible);
      close();
    };
  }, [loaded.id, finished]);

  return { run, hasStream };
}
