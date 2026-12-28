import { useEffect, useRef } from "react";

/** Leads to the first field that an answer marks as wrong. Give the form the returned ref. */
export function useWrongField<E extends HTMLElement = HTMLFormElement>(
  answer: unknown,
) {
  const form = useRef<E>(null);

  useEffect(() => {
    form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus();
  }, [answer]);

  return form;
}
