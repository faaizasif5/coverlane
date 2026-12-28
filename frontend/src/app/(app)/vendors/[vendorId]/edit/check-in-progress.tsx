import { Notice } from "@/components/notice";
import type { CheckInHistory } from "@/lib/api/vendors";

/**
 * Says what a change still affects. Reading a certificate does not use the vendor's details, so
 * they can change at any time.
 */
export function CheckInProgress({ checks }: { checks: CheckInHistory[] }) {
  const isOpen = (status: CheckInHistory["status"]) =>
    checks.some((check) => check.status === status);
  if (isOpen("queued") || isOpen("awaiting_confirmation")) {
    return (
      <Notice title="A check is in progress">
        It uses the name that is saved when you confirm the fields, and the
        email address that is saved then.
      </Notice>
    );
  }
  if (isOpen("awaiting_approval")) {
    return (
      <Notice title="An email waits for your decision">
        It was written with the current name and address. A change here does not
        reach it, but you can change the email itself before you approve it.
      </Notice>
    );
  }
  return null;
}
