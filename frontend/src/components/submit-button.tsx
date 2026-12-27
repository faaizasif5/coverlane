"use client";

import type { ComponentProps } from "react";

import { Button } from "@/components/ui/button";

/**
 * Sends its form, but only once. While that takes, it is not "disabled", because the keyboard would
 * then lose its place on the page.
 */
export function SubmitButton({
  pending,
  ...props
}: { pending: boolean } & Omit<
  ComponentProps<typeof Button>,
  "type" | "onClick" | "aria-disabled"
>) {
  return (
    <Button
      {...props}
      type="submit"
      aria-disabled={pending}
      // Enter in a field arrives here too, as a click.
      onClick={(event) => {
        if (pending) event.preventDefault();
      }}
    />
  );
}
