import { useSyncExternalStore } from "react";

const neverChanges = () => () => {};

/** False on the server, whose time zone is not the user's, and true in the browser. */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    neverChanges,
    () => true,
    () => false,
  );
}
