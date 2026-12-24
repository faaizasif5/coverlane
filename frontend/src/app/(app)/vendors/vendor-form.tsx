"use client";

import Link from "next/link";
import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { FormSection } from "@/components/form-section";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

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

  return (
    <form action={action}>
      <FormSection
        id="details"
        title="Details"
        description="We compare the name with each certificate. Emails that you approve only go to a test inbox in this demo."
        footer={
          <>
            <Button type="submit" disabled={pending}>
              {pending ? "Saving…" : submitLabel}
            </Button>
            <Button variant="ghost" asChild>
              <Link href={cancelHref}>Cancel</Link>
            </Button>
          </>
        }
      >
        <div className="space-y-2">
          <Label htmlFor="name">Company name</Label>
          <Input
            id="name"
            name="name"
            defaultValue={state.details.name}
            aria-describedby="name-hint"
            maxLength={200}
            required
          />
          <p id="name-hint" className="text-sm text-muted-foreground">
            As it should appear on the certificate. A different name counts as
            an issue.
          </p>
        </div>
        <div className="space-y-2">
          <Label htmlFor="contact_email">Contact email</Label>
          <Input
            id="contact_email"
            name="contact_email"
            type="email"
            defaultValue={state.details.contact_email}
            aria-describedby="email-hint"
            maxLength={254}
            required
          />
          <p id="email-hint" className="text-sm text-muted-foreground">
            Emails asking for corrections go here.
          </p>
        </div>
        <FormError>{pending ? null : state.error}</FormError>
      </FormSection>
    </form>
  );
}
