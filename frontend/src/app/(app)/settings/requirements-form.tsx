"use client";

import { useActionState } from "react";

import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Requirements } from "@/lib/api/requirements";

import { saveRequirements } from "./actions";
import { LIMITS, toForm } from "./limits";
import { Saved } from "./saved";

export function RequirementsForm({
  requirements,
}: {
  requirements: Requirements;
}) {
  const [{ typed, version, error, isSaved }, action, pending] = useActionState(
    saveRequirements,
    { typed: toForm(requirements), version: requirements.version },
  );

  return (
    <form
      action={action}
      aria-labelledby="requirements"
      className="space-y-5 rounded-lg border bg-card p-6"
    >
      <div className="space-y-1">
        <h2 id="requirements" className="font-medium">
          Requirements
        </h2>
        <p className="text-sm text-muted-foreground">
          What a certificate must show at least. The first values are samples,
          not advice.
        </p>
      </div>
      {LIMITS.map(({ name, label }) => (
        <div key={name} className="space-y-2">
          <Label htmlFor={name}>{label}</Label>
          <Input
            id={name}
            name={name}
            inputMode="numeric"
            defaultValue={typed.limits[name]}
            maxLength={20}
            required
          />
        </div>
      ))}
      <Label className="flex items-start gap-3 leading-normal font-normal">
        <input
          // React keeps the first default of a checkbox, so a new version needs a new one.
          key={`${version}-${typed.additionalInsured}`}
          type="checkbox"
          name="additional_insured"
          defaultChecked={typed.additionalInsured}
          className="mt-1 size-4 accent-primary"
        />
        We must be named as an additional insured
      </Label>
      <p className="text-sm text-muted-foreground">
        Changes apply to new checks. Earlier checks keep the requirements they
        started with.
      </p>
      <FormError>{pending ? null : error}</FormError>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={pending}>
          {pending ? "Saving…" : "Save requirements"}
        </Button>
        <Saved>
          {!pending && isSaved ? "Saved. New checks will use these." : null}
        </Saved>
      </div>
    </form>
  );
}
