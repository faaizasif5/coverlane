"use client";

import { Send } from "lucide-react";
import {
  type ReactNode,
  startTransition,
  useActionState,
  useState,
} from "react";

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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { Email } from "@/lib/api/checks";
import type { ActionResult } from "@/lib/explain-problem";
import { ignoreEnter } from "@/lib/ignore-enter";
import { useHydrated } from "@/lib/use-hydrated";

import { decide } from "../actions";
import { focusWork } from "./workspace";

const DRAFTED_BY: Record<Email["written_by"], string> = {
  llm: "An AI drafted this from the issues above. Read it and change anything you like.",
  saved:
    "An AI drafted this for the same issues earlier, and we saved it. Read it and change anything you like.",
  standard:
    "This uses our standard wording, because there was no usable AI draft. Change anything you like.",
  person: "A person changed this draft. Read it and change anything you like.",
};

type Choice = "approved" | "rejected";

export function EmailForm({
  checkId,
  email,
  isBroken,
}: {
  checkId: string;
  email: Email;
  isBroken: boolean;
}) {
  const work = useKept(
    `email/${email.id}`,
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
    async (_previous: ActionResult, decision: Choice) => {
      // Its steps open next, so nothing after that runs here.
      if (isBroken) work.forget();
      const outcome = await decide(
        checkId,
        decision === "approved"
          ? { decision, email_draft_id: email.id, recipient, subject, body }
          : { decision, email_draft_id: email.id },
        isBroken,
      );
      if (!outcome.error) {
        work.forget();
        focusWork();
      }
      return outcome;
    },
    {},
  );

  function change(typed: Partial<typeof work.value>) {
    work.change({ ...work.value, ...typed });
  }

  function send(decision: Choice) {
    setChoice(decision);
    startTransition(() => submit(decision));
  }

  return (
    <form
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
            {DRAFTED_BY[email.written_by]} This is a demo, so it goes to a test
            inbox and not to the vendor.
          </CardDescription>
        </CardHeader>
        <Line id="recipient" label="To">
          <Input
            id="recipient"
            type="email"
            value={recipient}
            onChange={(event) => change({ recipient: event.target.value })}
            maxLength={254}
            autoComplete="off"
            required
          />
        </Line>
        <Line id="subject" label="Subject">
          <Input
            id="subject"
            value={subject}
            onChange={(event) => change({ subject: event.target.value })}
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
            value={body}
            onChange={(event) => change({ body: event.target.value })}
            maxLength={20_000}
            className="min-h-48 leading-relaxed"
            required
          />
        </div>
        <div className="space-y-3 rounded-b-lg border-t bg-muted/60 px-5 py-3">
          <FormError>{pending ? null : result.error}</FormError>
          <div className="flex flex-wrap gap-3">
            <SubmitButton pending={pending} disabled={!hydrated}>
              <Send aria-hidden />
              {pending && choice === "approved"
                ? "Approving…"
                : "Approve and send"}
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

function Line({
  id,
  label,
  children,
}: {
  id: string;
  label: string;
  children: ReactNode;
}) {
  return (
    <div className="flex items-center gap-4 border-b px-5 py-2.5">
      <Label htmlFor={id} className="w-14 shrink-0 text-muted-foreground">
        {label}
      </Label>
      {children}
    </div>
  );
}
