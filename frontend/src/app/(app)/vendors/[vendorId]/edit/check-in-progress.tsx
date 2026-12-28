import { Notice } from "@/components/notice";
import type { CheckInHistory } from "@/lib/api/vendors";

/**
 * Says what a change still affects. Reading a certificate does not use the vendor's details, so
 * they can change at any time.
 */
export function CheckInProgress({ checks }: { checks: CheckInHistory[] }) {
  const isBeforeResult = checks.some(
    ({ status, issues }) =>
      status === "awaiting_confirmation" ||
      // A check is also queued between its result and its end.
      (status === "queued" && issues === null),
  );
  const hasEmailWaiting = checks.some(
    ({ status }) => status === "awaiting_approval",
  );
  return (
    <>
      {isBeforeResult && (
        <Notice title="A check is in progress">
          It will use the name and address that are saved here once its fields
          are confirmed.
        </Notice>
      )}
      {hasEmailWaiting && (
        <Notice title="An email waits for your decision">
          It keeps the name and address from when it was written. A change here
          does not reach it, but you can change the email itself before you
          approve it.
        </Notice>
      )}
    </>
  );
}
