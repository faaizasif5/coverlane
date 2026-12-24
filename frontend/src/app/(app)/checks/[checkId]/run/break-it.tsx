"use client";

import { Wrench } from "lucide-react";
import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import type { ActionResult } from "@/lib/explain-problem";

import { breakSample } from "../../actions";
import { FAULTS } from "./faults";

/** Starts another check of a sample, in which one step fails on purpose (ADR 20). */
export function BreakIt({ vendorId }: { vendorId: string }) {
  const [result, submit, pending] = useActionState(
    (_previous: ActionResult, form: FormData) => breakSample(vendorId, form),
    {},
  );

  return (
    <section
      aria-labelledby="break-it"
      className="rounded-lg border-2 border-dashed border-input/60 p-5"
    >
      <p className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
        <Wrench aria-hidden className="size-3.5" />
        Demo tools
      </p>
      <h2 id="break-it" className="mt-2 font-semibold">
        Break it
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        Start a new check of the expired sample and watch it recover. The fault
        is simulated and affects only that check. The recovery is real, with a
        shorter wait after a crash.
      </p>
      <form action={submit} className="mt-4 flex flex-col gap-4">
        <ul className="divide-y border-t">
          {Object.entries(FAULTS).map(([fault, { name, promise }]) => (
            <li key={fault} className="space-y-2.5 py-4 last:pb-0">
              <div>
                <h3 id={`fault-${fault}`} className="text-sm font-medium">
                  {name}
                </h3>
                <p className="text-sm text-muted-foreground">{promise}</p>
              </div>
              <Button
                type="submit"
                name="fault"
                value={fault}
                variant="outline"
                size="sm"
                disabled={pending}
                aria-describedby={`fault-${fault}`}
              >
                Break a check
              </Button>
            </li>
          ))}
        </ul>
        <p role="status" className="text-sm text-muted-foreground empty:hidden">
          {pending ? "Starting…" : null}
        </p>
        <FormError>{pending ? null : result.error}</FormError>
      </form>
    </section>
  );
}
