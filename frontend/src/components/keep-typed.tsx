"use client";

import {
  createContext,
  type ReactNode,
  useContext,
  useEffect,
  useState,
} from "react";

interface Kept {
  value: unknown;
  /** Something that a person would have to do again. */
  isWork: boolean;
}

const KeptContext = createContext<Map<string, Kept> | null>(null);

/**
 * Remembers what people typed while they move around in the app (ADR 34). It can come from a
 * certificate, so it is only in the memory of this tab. Whoever signs out leaves this behind.
 */
export function KeepTyped({ children }: { children: ReactNode }) {
  const [kept] = useState(() => new Map<string, Kept>());

  useEffect(() => {
    function ask(event: BeforeUnloadEvent) {
      if ([...kept.values()].some(({ isWork }) => isWork)) {
        event.preventDefault();
      }
    }
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [kept]);

  return <KeptContext value={kept}>{children}</KeptContext>;
}

/**
 * Like `useState`, but the value is still there when the person comes back to this page.
 * If it is work, the browser also asks before it is lost. Forget it once it has been sent.
 */
export function useKept<T>(
  key: string,
  initial: () => T,
  { isWork }: { isWork: boolean },
) {
  const kept = useKeptValues();
  const [value, setValue] = useState(() =>
    kept.has(key) ? (kept.get(key)?.value as T) : initial(),
  );
  return {
    value,
    change(next: T) {
      setValue(next);
      kept.set(key, { value: next, isWork });
    },
    forget() {
      kept.delete(key);
    },
  };
}

export function useKeptValues() {
  const kept = useContext(KeptContext);
  if (!kept) throw new Error("Not inside KeepTyped");
  return kept;
}
