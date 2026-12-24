import {
  CircleDashed,
  ClipboardCheck,
  Clock,
  type LucideIcon,
  TriangleAlert,
} from "lucide-react";
import type { ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import type { ListedVendor, Result } from "@/lib/api/vendors";

export type StandingId = Result["standing"] | "not_checked";

/** How a vendor stands, the most urgent first. Green would look like an approval. */
export const STANDINGS: {
  id: StandingId;
  title: string;
  variant: ComponentProps<typeof Badge>["variant"];
  icon: LucideIcon;
}[] = [
  {
    id: "issues_found",
    title: "Issues found",
    variant: "destructive",
    icon: TriangleAlert,
  },
  {
    id: "expiring_soon",
    title: "Expiring soon",
    variant: "warning",
    icon: Clock,
  },
  {
    id: "no_issues_found",
    title: "No issues found, please review",
    variant: "accent",
    icon: ClipboardCheck,
  },
  {
    id: "not_checked",
    title: "Not checked yet",
    variant: "secondary",
    icon: CircleDashed,
  },
];

export function standingOf({
  latest_result,
}: Pick<ListedVendor, "latest_result">): StandingId {
  return latest_result?.standing ?? "not_checked";
}

export function StandingBadge({ id }: { id: StandingId }) {
  const standing = STANDINGS.find((each) => each.id === id);
  if (!standing) return null;
  const { title, variant, icon: Icon } = standing;
  return (
    <Badge variant={variant}>
      <Icon aria-hidden />
      {title}
    </Badge>
  );
}
