"use client";

import { useSyncExternalStore } from "react";

type ApiStatus = "checking" | "waking" | "ready" | "failed";

const INTERVAL_MS = 3_000;
// Waking took up to a minute when we measured it (ADR 6).
const GIVE_UP_AFTER_MS = 180_000;
// The API sleeps after 15 minutes without visitors.
const READY_FOR_MS = 600_000;

// Shared by the whole page, so that several parts of it can wait for one answer.
let status: ApiStatus = "checking";
let readyAt = 0;
let waking: Promise<boolean> | null = null;
const listeners = new Set<() => void>();

/** Waits until the API answers. Says no if it does not in time. */
export function wakeApi({ isDown = false } = {}): Promise<boolean> {
  const wasReady = status === "ready" && Date.now() - readyAt < READY_FOR_MS;
  if (wasReady && !isDown) return Promise.resolve(true);
  waking ??= waitUntilReady().finally(() => {
    waking = null;
  });
  return waking;
}

export function useApiStatus(): ApiStatus {
  return useSyncExternalStore(
    subscribe,
    () => status,
    () => "checking",
  );
}

async function waitUntilReady(): Promise<boolean> {
  const giveUpAt = Date.now() + GIVE_UP_AFTER_MS;
  setStatus("checking");
  while (!(await isAvailable())) {
    if (Date.now() >= giveUpAt) {
      setStatus("failed");
      return false;
    }
    setStatus("waking");
    await new Promise((resolve) => setTimeout(resolve, INTERVAL_MS));
  }
  readyAt = Date.now();
  setStatus("ready");
  return true;
}

async function isAvailable(): Promise<boolean> {
  try {
    const response = await fetch("/api-status", {
      signal: AbortSignal.timeout(10_000),
    });
    const answer: { available?: unknown } = await response.json();
    return answer.available === true;
  } catch {
    // Offline, for example. The next attempt may work.
    return false;
  }
}

function setStatus(next: ApiStatus) {
  status = next;
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}
