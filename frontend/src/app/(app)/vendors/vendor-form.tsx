"use client";

import Link from "next/link";
import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { FormSection } from "@/components/form-section";
import { SubmitButton } from "@/components/submit-button";
import { TextField } from "@/components/text-field";
import { Button } from "@/components/ui/button";
import { useWrongField } from "@/lib/use-wrong-field";

import type { VendorFormState } from "./actions";

export function VendorForm({
  save,
  details,
  submitLabel,
  cancelHref,
}: {
  save: (state: VendorFormState, form: FormData) => Promise<VendorFormState>;
  details: VendorFormState["details"];
  submitLabel: string;
  cancelHref: string;
}) {
  const [state, action, pending] = useActionState(save, { details });
  const form = useWrongField(state);

  return (
    <form ref={form} action={action}>
      <FormSection
        id="details"
        title="Details"
        description="We compare the name with each certificate. Emails that you approve only go to a test inbox in this demo."
        footer={
          <>
            <SubmitButton pending={pending}>
              {pending ? "Saving…" : submitLabel}
            </SubmitButton>
            <Button variant="ghost" asChild>
              <Link href={cancelHref}>Cancel</Link>
            </Button>
          </>
        }
      >
        <TextField
          name="name"
          label="Company name"
          hint="As it should appear on the certificate. A different name counts as an issue."
          error={state.wrong?.name}
          defaultValue={state.details.name}
          maxLength={200}
          required
        />
        <TextField
          name="contact_email"
          label="Contact email"
          hint="Emails asking for corrections go here."
          error={state.wrong?.contact_email}
          type="email"
          defaultValue={state.details.contact_email}
          maxLength={254}
          required
        />
        <FormError>{pending ? null : state.error}</FormError>
      </FormSection>
    </form>
  );
}
