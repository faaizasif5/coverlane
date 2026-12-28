import { CheckStatus, needsPerson, OpenCheck } from "@/components/check-status";
import type { ListedVendor } from "@/lib/api/vendors";

/** What happens now, unless the newest check has finished and is the one shown. */
export function CheckProgress({ vendor }: { vendor: ListedVendor }) {
  const { latest_check: check, latest_result: result } = vendor;
  if (!check) {
    return (
      <span className="text-sm text-muted-foreground">No certificate yet</span>
    );
  }
  const isNewer = result !== null && result.check_id !== check.id;
  if (!isNewer && check.status === "completed") return null;
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      {isNewer && (
        <span className="text-muted-foreground">New certificate:</span>
      )}
      <CheckStatus status={check.status} />
      {needsPerson(check.status) && (
        <OpenCheck check={check} about={vendor.name} />
      )}
    </div>
  );
}
