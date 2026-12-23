"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { nameCompany } from "./actions";

export function WelcomeForm() {
  const [state, action, pending] = useActionState(nameCompany, { name: "" });

  return (
    <form action={action} className="space-y-5">
      <div className="space-y-2">
        <Label htmlFor="name">Company name</Label>
        <Input
          id="name"
          name="name"
          autoComplete="organization"
          defaultValue={state.name}
          aria-describedby="name-hint"
          maxLength={200}
          required
        />
        <p id="name-hint" className="text-sm text-muted-foreground">
          Certificates must name this company as the certificate holder.
        </p>
      </div>
      <FormError>{pending ? null : state.error}</FormError>
      <Button type="submit" size="lg" className="w-full" disabled={pending}>
        {pending ? "Saving…" : "Continue"}
      </Button>
    </form>
  );
}
