"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { SubmitButton } from "@/components/submit-button";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { Sample } from "@/lib/api/vendors";
import { formatDate } from "@/lib/dates";
import type { ActionResult } from "@/lib/explain-problem";
import { SAMPLE_DAY } from "@/lib/sample-policies";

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
    <section aria-labelledby="samples">
      <Card>
        <CardHeader>
          <CardTitle id="samples">Check a sample</CardTitle>
          <CardDescription>
            Made-up certificates, checked for {formatDate(SAMPLE_DAY)}. The AI’s
            replies were saved earlier.
            {!isGuest &&
              " They name other companies, so you also see issues about the names."}
          </CardDescription>
        </CardHeader>
        <form action={submit}>
          <ul className="divide-y">
            {SAMPLES.map(({ sample, name, description }) => (
              <li key={sample} className="space-y-2.5 px-5 py-4">
                <div className="space-y-0.5">
                  <h3 id={`sample-${sample}`} className="text-sm font-medium">
                    {name}
                  </h3>
                  <p className="text-sm text-muted-foreground">{description}</p>
                </div>
                <SubmitButton
                  name="sample"
                  value={sample}
                  variant="outline"
                  size="sm"
                  pending={pending}
                  aria-describedby={`sample-${sample}`}
                >
                  Check this one
                </SubmitButton>
              </li>
            ))}
          </ul>
          <div className="flex flex-col gap-3 *:mx-5 *:last:mb-4">
            <p
              role="status"
              className="text-sm text-muted-foreground empty:hidden"
            >
              {pending ? "Starting…" : null}
            </p>
            <FormError>{pending ? null : result.error}</FormError>
          </div>
        </form>
      </Card>
    </section>
  );
}
