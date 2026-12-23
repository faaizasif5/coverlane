"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import type { Sample } from "@/lib/api/vendors";
import type { ActionResult } from "@/lib/explain-problem";

import { checkSample } from "../actions";

const SAMPLES: { sample: Sample; name: string; description: string }[] = [
  {
    sample: "expired",
    name: "Expired policy",
    description: "Finds the problem and drafts an email to the vendor.",
  },
  {
    sample: "corrected",
    name: "Corrected certificate",
    description: "Try it after the first one to see what it fixed.",
  },
  {
    sample: "hidden_instructions",
    name: "Hidden instructions",
    description:
      "The PDF tells the AI to report better values. You see what happens.",
  },
];

export function SamplePicker({
  vendorId,
  isGuest,
}: {
  vendorId: string;
  isGuest: boolean;
}) {
  const [result, submit, pending] = useActionState(
    (_previous: ActionResult, form: FormData) => checkSample(vendorId, form),
    {},
  );

  return (
    <section
      aria-labelledby="samples"
      className="space-y-5 rounded-lg border bg-card p-6"
    >
      <div className="space-y-1">
        <h2 id="samples" className="font-medium">
          Check a sample
        </h2>
        <p className="text-sm text-muted-foreground">
          Made-up certificates, checked for 1 December 2026. The AI’s replies
          were saved earlier.
          {!isGuest &&
            " They name other companies, so you also see issues about the names."}
        </p>
      </div>
      <form action={submit} className="space-y-4">
        <ul className="space-y-4">
          {SAMPLES.map(({ sample, name, description }) => (
            <li key={sample} className="space-y-2">
              <div>
                <h3 id={`sample-${sample}`} className="text-sm font-medium">
                  {name}
                </h3>
                <p className="text-sm text-muted-foreground">{description}</p>
              </div>
              <Button
                type="submit"
                name="sample"
                value={sample}
                variant="outline"
                size="sm"
                disabled={pending}
                aria-describedby={`sample-${sample}`}
              >
                Check this one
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
