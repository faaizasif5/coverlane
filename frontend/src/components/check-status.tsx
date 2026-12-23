import type { ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import type { Check } from "@/lib/api/vendors";

const STATUSES: Record<
  Check["status"],
  { label: string; variant: ComponentProps<typeof Badge>["variant"] }
> = {
  queued: { label: "Checking", variant: "secondary" },
  // The accent color marks what waits for a person.
  awaiting_confirmation: { label: "Ready to review", variant: "default" },
  awaiting_approval: { label: "Email needs approval", variant: "default" },
  completed: { label: "Finished", variant: "outline" },
  failed: { label: "Failed", variant: "destructive" },
};

export function CheckStatus({ status }: { status: Check["status"] }) {
  const { label, variant } = STATUSES[status];
  return <Badge variant={variant}>{label}</Badge>;
}
