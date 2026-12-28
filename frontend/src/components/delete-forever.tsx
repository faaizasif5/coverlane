"use client";

import { type ReactNode, startTransition, useActionState, useRef } from "react";

import { FormError } from "@/components/form-error";
import { FormSection } from "@/components/form-section";
import { SubmitButton } from "@/components/submit-button";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
} from "@/components/ui/alert-dialog";
import type { ActionResult } from "@/lib/explain-problem";

/** Deletes something for good, after a question. `onAsk` can keep it closed while a field is wrong. */
export function DeleteForever({
  id,
  title,
  description,
  label,
  question,
  isAsking,
  onAsk,
  remove,
  children,
}: {
  id: string;
  title: string;
  description: string;
  /** Of both buttons. */
  label: string;
  question: { title: string; text: string };
  isAsking: boolean;
  onAsk: (isAsking: boolean) => void;
  /** Leads to another page if it worked. */
  remove: () => Promise<ActionResult>;
  children: ReactNode;
}) {
  const [result, submit, pending] = useActionState(
    async (): Promise<ActionResult> => remove(),
    {},
  );

  const button = useRef<HTMLButtonElement>(null);

  return (
    <form
      aria-labelledby={id}
      onSubmit={(event) => {
        event.preventDefault();
        onAsk(true);
      }}
    >
      <FormSection
        id={id}
        title={title}
        description={description}
        footer={
          <SubmitButton ref={button} pending={pending} variant="destructive">
            {pending ? "Deleting…" : label}
          </SubmitButton>
        }
      >
        {children}
        <FormError>{pending ? null : result.error}</FormError>
      </FormSection>
      <AlertDialog open={isAsking} onOpenChange={onAsk}>
        <AlertDialogContent
          title={question.title}
          description={question.text}
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            button.current?.focus();
          }}
        >
          <AlertDialogCancel>Keep it</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            onClick={() => startTransition(submit)}
          >
            {label}
          </AlertDialogAction>
        </AlertDialogContent>
      </AlertDialog>
    </form>
  );
}
