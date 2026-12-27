"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { FormSection } from "@/components/form-section";
import { SubmitButton } from "@/components/submit-button";
import { TextField } from "@/components/text-field";
import { useWrongField } from "@/lib/use-wrong-field";

import { saveCompany } from "./actions";
import { Saved } from "./saved";

export function CompanyForm({ name }: { name: string }) {
  const [state, action, pending] = useActionState(saveCompany, { name });
  const form = useWrongField(state);

  return (
    <form ref={form} action={action} aria-labelledby="company">
      <FormSection
        id="company"
        title="Your company"
        description="Certificates must name this company as the certificate holder."
        footer={
          <>
            <SubmitButton pending={pending}>
              {pending ? "Saving…" : "Save name"}
            </SubmitButton>
            <Saved>{!pending && state.isSaved ? "Saved." : null}</Saved>
          </>
        }
      >
        <TextField
          name="name"
          label="Company name"
          hint="A new name also applies to checks that have no result yet."
          error={state.nameError}
          defaultValue={state.name}
          maxLength={200}
          required
        />
        <FormError>{pending ? null : state.error}</FormError>
      </FormSection>
    </form>
  );
}
