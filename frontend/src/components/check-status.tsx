import {
  CircleCheck,
  CircleX,
  Eye,
  LoaderCircle,
  type LucideIcon,
  Mail,
} from "lucide-react";
import Link from "next/link";
import type { ComponentProps } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
  // Quiet, because the button beside it is what to choose.
  awaiting_confirmation: {
    label: "Ready to review",
    variant: "accent",
    icon: Eye,
  },
  awaiting_approval: {
    label: "Email needs approval",
    variant: "accent",
    icon: Mail,
  },
  completed: { label: "Finished", variant: "outline", icon: CircleCheck },
  failed: { label: "Failed", variant: "destructive", icon: CircleX },
};

export function needsPerson(status: Check["status"]): boolean {
  return status === "awaiting_confirmation" || status === "awaiting_approval";
}

/** Opens a check. The strongest color marks what waits for a person. */
export function OpenCheck({ check, about }: { check: Check; about: string }) {
  const isWaiting = needsPerson(check.status);
  return (
    <Button
      variant={isWaiting ? "default" : "outline"}
      size="sm"
      // Above the link that makes the whole row of a list clickable.
      className="relative"
      asChild
    >
      <Link href={`/checks/${check.id}`}>
        <span>
          {isWaiting ? "Review" : "View"}
          <span className="sr-only">: {about}</span>
        </span>
      </Link>
    </Button>
  );
}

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
