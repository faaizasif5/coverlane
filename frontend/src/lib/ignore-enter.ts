import type { KeyboardEvent } from "react";

/** Enter in a text field would submit the form, which is too easy to do by accident here. */
export function ignoreEnter(event: KeyboardEvent) {
  if (event.key === "Enter" && event.target instanceof HTMLInputElement) {
    event.preventDefault();
  }
}
