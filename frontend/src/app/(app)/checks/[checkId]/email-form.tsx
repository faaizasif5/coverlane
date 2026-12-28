"use client";

import { Check, Send } from "lucide-react";
import { startTransition, useActionState, useState } from "react";

import { FormError } from "@/components/form-error";
import { useKept } from "@/components/keep-typed";
import { SubmitButton } from "@/components/submit-button";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { Email } from "@/lib/api/checks";
import { type ActionResult, EMAIL_NEEDED } from "@/lib/explain-problem";
import { ignoreEnter } from "@/lib/ignore-enter";
import { useHydrated } from "@/lib/use-hydrated";
import { useWrongField } from "@/lib/use-wrong-field";

import { decide } from "../actions";
import type { Delivery } from "./delivery";
import { DRAFTED_BY, EmailFields } from "./email-fields";
import { typedEmails } from "./forget-sent";
import { focusWork } from "./workspace";

interface Answer extends ActionResult {
  recipientError?: string;
}

const AFTER_APPROVAL: Record<Delivery, string> = {
  test_inbox:
    "This is a demo, so it goes to a test inbox and not to the vendor.",
  by_person:
    "Nothing is sent from here. Once you approve it, you send it from your own email app.",
  sample: "This is about a sample, so it is not sent.",
};

type Choice = "approved" | "rejected";

export function EmailForm({
  checkId,
  email,
  isBroken,
  delivery,
}: {
  checkId: string;
  email: Email;
  isBroken: boolean;
  delivery: Delivery;
}) {
  const work = useKept(
    typedEmails(checkId) + email.id,
    () => ({
      recipient: email.recipient,
      subject: email.subject,
      body: email.body,
    }),
    { isWork: true },
  );
  const { recipient, subject, body } = work.value;
  const [choice, setChoice] = useState<Choice>();
  const [isAsking, setIsAsking] = useState(false);
  // Before that, a browser would submit the form by itself and reload the page.
  const hydrated = useHydrated();
  const [result, submit, pending] = useActionState(
    async (_previous: Answer, decision: Choice): Promise<Answer> => {
      const outcome = await decide(
        checkId,
        decision === "approved"
          ? { decision, email_draft_id: email.id, recipient, subject, body }
          : { decision, email_draft_id: email.id },
        isBroken,
      );
      if (!outcome.error) focusWork();
      // The API does not say what it refused, and a browser accepts more addresses than it does.
      return outcome.error && decision === "approved" && !isAddress(recipient)
        ? { recipientError: EMAIL_NEEDED }
        : outcome;
    },
    {},
  );

  const form = useWrongField(result);
  const isSent = delivery === "test_inbox";
  const recipientError = pending ? undefined : result.recipientError;

  function send(decision: Choice) {
    setChoice(decision);
    startTransition(() => submit(decision));
  }

  return (
    <form
      ref={form}
      onSubmit={(event) => {
        event.preventDefault();
        send("approved");
      }}
      onKeyDown={ignoreEnter}
      aria-labelledby="email"
    >
      <Card>
        <CardHeader>
          <CardTitle id="email">Email to the vendor</CardTitle>
          <CardDescription>
            {DRAFTED_BY[email.written_by]} {AFTER_APPROVAL[delivery]}
          </CardDescription>
        </CardHeader>
        <EmailFields
          email={work.value}
          onChange={work.change}
          recipientError={recipientError}
        />
        <div className="space-y-3 rounded-b-lg border-t bg-muted/60 px-5 py-3">
          <FormError>{pending ? null : result.error}</FormError>
          <div className="flex flex-wrap gap-3">
            <SubmitButton pending={pending} disabled={!hydrated}>
              {isSent ? <Send aria-hidden /> : <Check aria-hidden />}
              {pending && choice === "approved"
                ? "Approving…"
                : isSent
                  ? "Approve and send"
                  : "Approve"}
            </SubmitButton>
            <AlertDialog
              open={isAsking}
              onOpenChange={(isOpen) => setIsAsking(isOpen && !pending)}
            >
              <AlertDialogTrigger asChild>
                <Button
                  type="button"
                  variant="outline"
                  disabled={!hydrated}
                  aria-disabled={pending}
                >
                  {pending && choice === "rejected" ? "Rejecting…" : "Reject"}
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent
                title="Reject this email?"
                description="The check then ends without an email to the vendor. This cannot be undone."
              >
                <AlertDialogCancel>Keep it</AlertDialogCancel>
                <AlertDialogAction
                  variant="destructive"
                  onClick={() => send("rejected")}
                >
                  Reject email
                </AlertDialogAction>
              </AlertDialogContent>
            </AlertDialog>
          </div>
        </div>
      </Card>
    </form>
  );
}

function isAddress(text: string) {
  return /^[^\s@,;<>]+@[^\s@,;<>]+\.[^\s@,;<>.]+$/.test(text.trim());
}
