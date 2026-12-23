"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { signUp } from "./actions";
import { MIN_PASSWORD_LENGTH } from "./password-limits";

export function SignUpForm() {
  const [state, action, pending] = useActionState(signUp, { email: "" });

  if (state.isSent) {
    return (
      <div role="status" className="space-y-2">
        <h2 className="font-medium">Check your email</h2>
        <p className="text-sm break-words text-muted-foreground">
          Open the link we sent to {state.email} in this browser. If nothing
          arrives, you may already have an account.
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
          autoComplete="username"
          defaultValue={state.email}
          maxLength={254}
          required
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="password">Password</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete="new-password"
          aria-describedby="password-hint"
          minLength={MIN_PASSWORD_LENGTH}
          required
        />
        <p id="password-hint" className="text-sm text-muted-foreground">
          At least {MIN_PASSWORD_LENGTH} characters.
        </p>
      </div>
      <FormError>{pending ? null : state.error}</FormError>
      <Button type="submit" size="lg" className="w-full" disabled={pending}>
        {pending ? "Signing up…" : "Sign up"}
      </Button>
    </form>
  );
}
