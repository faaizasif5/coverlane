import {
  CircleCheck,
  CircleX,
  Eye,
  LoaderCircle,
  type LucideIcon,
  Mail,
} from "lucide-react";
import type { ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import type { Check } from "@/lib/api/vendors";

const STATUSES: Record<
  Check["status"],
  {
    label: string;
    variant: ComponentProps<typeof Badge>["variant"];
    icon: LucideIcon;
  }
> = {
  queued: { label: "Checking", variant: "info", icon: LoaderCircle },
  // The strongest color marks what waits for a person.
  awaiting_confirmation: {
    label: "Ready to review",
    variant: "default",
    icon: Eye,
  },
  awaiting_approval: {
    label: "Email needs approval",
    variant: "default",
    icon: Mail,
  },
  completed: { label: "Finished", variant: "outline", icon: CircleCheck },
  failed: { label: "Failed", variant: "destructive", icon: CircleX },
};

export function CheckStatus({ status }: { status: Check["status"] }) {
  const { label, variant, icon: Icon } = STATUSES[status];
  return (
    <Badge variant={variant}>
      <Icon
        aria-hidden
        className={status === "queued" ? "motion-safe:animate-spin" : undefined}
      />
      {label}
    </Badge>
  );
}
