"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { SubmitButton } from "@/components/submit-button";
import { TextField } from "@/components/text-field";
import { useWrongField } from "@/lib/use-wrong-field";

import { nameCompany } from "./actions";

export function WelcomeForm() {
  const [state, action, pending] = useActionState(nameCompany, { name: "" });
  const form = useWrongField(state);

  return (
    <form ref={form} action={action} className="space-y-5">
      <TextField
        name="name"
        label="Company name"
        hint="Certificates must name this company as the certificate holder."
        error={state.nameError}
        autoComplete="organization"
        defaultValue={state.name}
        maxLength={200}
        required
      />
      <FormError>{pending ? null : state.error}</FormError>
      <SubmitButton size="lg" className="w-full" pending={pending}>
        {pending ? "Saving…" : "Continue"}
      </SubmitButton>
    </form>
  );
}
