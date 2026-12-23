"use client";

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
      className="space-y-5 rounded-lg border bg-card p-6"
    >
      <div className="space-y-1">
        <h2 id="break-it" className="font-medium">
          Break it
        </h2>
        <p className="text-sm text-muted-foreground">
          Start a new check of the expired sample and watch it recover. The
          fault is simulated and affects only that check. The recovery is real,
          with a shorter wait after a crash.
        </p>
      </div>
      <form action={submit} className="space-y-4">
        <ul className="space-y-4">
          {Object.entries(FAULTS).map(([fault, { name, promise }]) => (
            <li
              key={fault}
              className="space-y-2 sm:flex sm:items-center sm:justify-between sm:gap-6 sm:space-y-0"
            >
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
