"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { sendLink } from "./actions";

/** Creates an account if the person has none. */
export function EmailLinkForm() {
  const [state, action, pending] = useActionState(sendLink, { email: "" });

  if (state.isSent) {
    return (
      <div role="status" className="space-y-2">
        <h2 className="font-medium">Check your email</h2>
        <p className="text-sm break-words text-muted-foreground">
          We sent a link to {state.email}. Open it in this browser to continue.
        </p>
      </div>
    );
  }
  return (
    <form action={action} className="space-y-5">
      <div className="space-y-2">
        <Label htmlFor="email">Email</Label>
        <Input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          defaultValue={state.email}
          aria-describedby="email-hint"
          maxLength={254}
          required
        />
        <p id="email-hint" className="text-sm text-muted-foreground">
          We send you a link that signs you in. It also creates your account if
          you are new.
        </p>
      </div>
      <FormError>{pending ? null : state.error}</FormError>
      <Button type="submit" size="lg" className="w-full" disabled={pending}>
        {pending ? "Sending…" : "Email me a link"}
      </Button>
    </form>
  );
}
