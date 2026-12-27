"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { FormSection } from "@/components/form-section";
import { SubmitButton } from "@/components/submit-button";
import { TextField } from "@/components/text-field";
import { Label } from "@/components/ui/label";
import type { Requirements } from "@/lib/api/requirements";
import { useWrongField } from "@/lib/use-wrong-field";

import { saveRequirements } from "./actions";
import { LIMIT_NEEDED, LIMITS, toForm } from "./limits";
import { Saved } from "./saved";

export function RequirementsForm({
  requirements,
}: {
  requirements: Requirements;
}) {
  const [state, action, pending] = useActionState(saveRequirements, {
    typed: toForm(requirements),
    version: requirements.version,
  });
  const { typed, version, wrong, error, hasConflict, isSaved } = state;
  const form = useWrongField(state);

  return (
    <form ref={form} action={action} aria-labelledby="requirements">
      <FormSection
        id="requirements"
        title="Requirements"
        description={
          <>
            <p>
              What a certificate must show at least. The first values are
              samples, not advice.
            </p>
            <p>
              Changes apply to new checks. Earlier checks keep the requirements
              they started with.
            </p>
          </>
        }
        footer={
          <>
            <SubmitButton pending={pending}>
              {pending ? "Saving…" : "Save requirements"}
            </SubmitButton>
            <Saved>
              {!pending && isSaved ? "Saved. New checks will use these." : null}
            </Saved>
          </>
        }
      >
        {LIMITS.map(({ name, label }) => (
          <TextField
            key={name}
            name={name}
            label={label}
            error={wrong?.includes(name) ? LIMIT_NEEDED : undefined}
            inputMode="numeric"
            defaultValue={typed.limits[name]}
            maxLength={20}
            required
          />
        ))}
        <Label className="flex items-start gap-3 leading-normal font-normal">
          <input
            // React keeps the first default of a checkbox, so a new version needs a new one.
            key={`${version}-${typed.additionalInsured}`}
            type="checkbox"
            name="additional_insured"
            defaultChecked={typed.additionalInsured}
            className="mt-0.5 size-4 shrink-0 accent-primary"
          />
          We must be named as an additional insured
        </Label>
        <FormError tone={hasConflict ? "warning" : "error"}>
          {pending ? null : error}
        </FormError>
      </FormSection>
    </form>
  );
}
