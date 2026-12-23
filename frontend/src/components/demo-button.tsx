"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import type { ActionResult } from "@/lib/explain-problem";

export function DemoButton({
  open,
  children,
}: {
  open: () => Promise<ActionResult>;
  children: string;
}) {
  const [result, action, pending] = useActionState<ActionResult>(open, {});

  return (
    <form action={action} className="space-y-3">
      <Button type="submit" size="lg" disabled={pending}>
        {pending ? "Opening the demo…" : children}
      </Button>
      <FormError>{pending ? null : result.error}</FormError>
    </form>
  );
}
