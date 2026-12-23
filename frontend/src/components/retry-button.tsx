"use client";

import { useActionState } from "react";

import { retry } from "@/app/(app)/checks/actions";
import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import type { ActionResult } from "@/lib/explain-problem";

export function RetryButton({ checkId }: { checkId: string }) {
  const [result, action, pending] = useActionState<ActionResult>(
    () => retry(checkId),
    {},
  );

  return (
    <form action={action} className="flex flex-wrap items-center gap-3">
      <FormError>{pending ? null : result.error}</FormError>
      <Button type="submit" variant="outline" size="sm" disabled={pending}>
        {pending ? "Starting…" : "Try again"}
      </Button>
    </form>
  );
}
