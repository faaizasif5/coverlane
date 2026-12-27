"use client";

import { useActionState } from "react";

import { retry } from "@/app/(app)/checks/actions";
import { FormError } from "@/components/form-error";
import { SubmitButton } from "@/components/submit-button";
import type { ActionResult } from "@/lib/explain-problem";

export function RetryButton({ checkId }: { checkId: string }) {
  const [result, action, pending] = useActionState<ActionResult>(
    () => retry(checkId),
    {},
  );

  return (
    <form action={action} className="flex flex-wrap items-center gap-3">
      <FormError>{pending ? null : result.error}</FormError>
      <SubmitButton variant="outline" size="sm" pending={pending}>
        {pending ? "Starting…" : "Try again"}
      </SubmitButton>
    </form>
  );
}
