import { useEffect, useRef } from "react";

/** Leads to the first field that an answer marks as wrong. Give the form the returned ref. */
export function useWrongField(answer: unknown) {
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    form.current?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus();
  }, [answer]);

  return form;
}
