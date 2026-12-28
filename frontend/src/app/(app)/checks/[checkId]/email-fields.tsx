import type { ReactNode } from "react";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { Email } from "@/lib/api/checks";

export type EmailText = Pick<Email, "recipient" | "subject" | "body">;

export const DRAFTED_BY: Record<Email["written_by"], string> = {
  llm: "An AI drafted this from the issues above. Read it and change anything you like.",
  saved:
    "An AI drafted this for the same issues earlier, and we saved it. Read it and change anything you like.",
  standard:
    "This uses our standard wording, because there was no usable AI draft. Change anything you like.",
  person: "A person changed this draft. Read it and change anything you like.",
};

/** The email to a vendor, which a person can change. */
export function EmailFields({
  email,
  onChange,
  recipientError,
}: {
  email: EmailText;
  onChange: (email: EmailText) => void;
  recipientError?: string | undefined;
}) {
  return (
    <>
      <Line id="recipient" label="To" error={recipientError}>
        <Input
          id="recipient"
          type="email"
          value={email.recipient}
          onChange={(event) =>
            onChange({ ...email, recipient: event.target.value })
          }
          aria-invalid={Boolean(recipientError)}
          aria-describedby={recipientError && "recipient-error"}
          maxLength={254}
          autoComplete="off"
          required
        />
      </Line>
      <Line id="subject" label="Subject">
        <Input
          id="subject"
          value={email.subject}
          onChange={(event) =>
            onChange({ ...email, subject: event.target.value })
          }
          maxLength={998}
          autoComplete="off"
          required
        />
      </Line>
      <div className="px-5 py-4">
        <Label htmlFor="body" className="sr-only">
          Text
        </Label>
        <Textarea
          id="body"
          value={email.body}
          onChange={(event) => onChange({ ...email, body: event.target.value })}
          maxLength={20_000}
          className="min-h-48 leading-relaxed"
          required
        />
      </div>
    </>
  );
}

function Line({
  id,
  label,
  error,
  children,
}: {
  id: string;
  label: string;
  error?: string | undefined;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b px-5 py-2.5">
      <Label htmlFor={id} className="w-14 shrink-0 text-muted-foreground">
        {label}
      </Label>
      <div className="min-w-0 flex-1">{children}</div>
      {error && (
        <p
          id={`${id}-error`}
          className="w-full text-sm font-medium text-destructive-text"
        >
          {error}
        </p>
      )}
    </div>
  );
}
