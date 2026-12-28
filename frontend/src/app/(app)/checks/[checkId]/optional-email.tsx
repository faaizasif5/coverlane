"use client";

import { useKept, useKeptValues } from "@/components/keep-typed";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { Email } from "@/lib/api/checks";

import { DRAFTED_BY, EmailFields, type EmailText } from "./email-fields";
import { typedDraft } from "./forget-sent";
import { SendYourself } from "./send-yourself";

/**
 * An email that people with an account can use, change or ignore. The check does not wait for it,
 * and the app never learns whether it was sent (ADR 39).
 */
export function OptionalEmail({
  checkId,
  email,
}: {
  checkId: string;
  email: Email;
}) {
  const key = typedDraft(checkId);
  const kept = useKeptValues();
  const { value, change } = useKept<EmailText>(
    key,
    () => ({
      recipient: email.recipient,
      subject: email.subject,
      body: email.body,
    }),
    { isWork: true },
  );

  return (
    <section aria-labelledby="email">
      <Card>
        <CardHeader>
          <CardTitle id="email">Email you can send</CardTitle>
          <CardDescription>
            {DRAFTED_BY[email.written_by]} Using it is up to you. Nothing is
            sent from here, and your changes are not saved.
          </CardDescription>
        </CardHeader>
        <EmailFields email={value} onChange={change} />
        <SendYourself
          email={value}
          onUsed={() => {
            // The changes are elsewhere now, so the browser need not ask before they are lost.
            if (kept.has(key)) kept.set(key, { value, isWork: false });
          }}
        />
      </Card>
    </section>
  );
}
