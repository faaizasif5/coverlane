"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { FormSection } from "@/components/form-section";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { saveCompany } from "./actions";
import { Saved } from "./saved";

export function CompanyForm({ name }: { name: string }) {
  const [state, action, pending] = useActionState(saveCompany, { name });

  return (
    <form action={action} aria-labelledby="company">
      <FormSection
        id="company"
        title="Your company"
        description="Certificates must name this company as the certificate holder."
        footer={
          <>
            <Button type="submit" disabled={pending}>
              {pending ? "Saving…" : "Save name"}
            </Button>
            <Saved>{!pending && state.isSaved ? "Saved." : null}</Saved>
          </>
        }
      >
        <div className="space-y-2">
          <Label htmlFor="name">Company name</Label>
          <Input
            id="name"
            name="name"
            defaultValue={state.name}
            aria-describedby="name-hint"
            maxLength={200}
            required
          />
          <p id="name-hint" className="text-sm text-muted-foreground">
            A new name also applies to checks that have no result yet.
          </p>
        </div>
        <FormError>{pending ? null : state.error}</FormError>
      </FormSection>
    </form>
  );
}
