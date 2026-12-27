import type { ComponentProps } from "react";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

/** An input with its label, a hint, and what is wrong with it. */
export function TextField({
  name,
  label,
  hint,
  error,
  ...props
}: {
  name: string;
  label: string;
  hint?: string;
  error?: string | undefined;
} & Omit<
  ComponentProps<typeof Input>,
  "id" | "aria-invalid" | "aria-describedby"
>) {
  const about = [error && `${name}-error`, hint && `${name}-hint`];
  return (
    <div className="space-y-2">
      <Label htmlFor={name}>{label}</Label>
      <Input
        {...props}
        id={name}
        name={name}
        aria-invalid={Boolean(error)}
        aria-describedby={about.filter(Boolean).join(" ") || undefined}
      />
      {error && (
        <p
          id={`${name}-error`}
          className="text-sm font-medium text-destructive-text"
        >
          {error}
        </p>
      )}
      {hint && (
        <p id={`${name}-hint`} className="text-sm text-muted-foreground">
          {hint}
        </p>
      )}
    </div>
  );
}
