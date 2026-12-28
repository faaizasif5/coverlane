import {
  CircleAlert,
  CircleCheck,
  CircleX,
  Clock,
  type LucideIcon,
  Mail,
  MailCheck,
} from "lucide-react";

import { LocalTime } from "@/components/local-time";
import { Card, CardTitle } from "@/components/ui/card";
import type { Email } from "@/lib/api/checks";

import type { Delivery } from "./delivery";
import { SendYourself } from "./send-yourself";

/** An email that can no longer be changed here. */
export function DecidedEmail({
  email,
  hasFailed,
  delivery,
}: {
  email: Email;
  hasFailed: boolean;
  delivery: Delivery;
}) {
  const { title, icon: Icon, color } = outcomeOf(email, hasFailed, delivery);
  const isSent = delivery === "test_inbox" && email.sent_at;
  return (
    <section aria-labelledby="email">
      <Card>
        <div className="flex items-start gap-3 border-b px-5 py-4">
          <Icon aria-hidden className={`mt-0.5 size-4 shrink-0 ${color}`} />
          <div className="min-w-0">
            <CardTitle id="email">{title}</CardTitle>
            {isSent ? (
              <LocalTime label="Sent" value={isSent} />
            ) : (
              email.decided_at && (
                <LocalTime
                  label={
                    email.decision === "approved" ? "Approved" : "Rejected"
                  }
                  value={email.decided_at}
                />
              )
            )}
          </div>
        </div>
        <dl className="text-sm">
          {[
            { label: "To", value: email.recipient },
            { label: "Subject", value: email.subject },
          ].map(({ label, value }) => (
            <div key={label} className="flex gap-4 border-b px-5 py-2.5">
              <dt className="w-14 shrink-0 text-muted-foreground">{label}</dt>
              <dd className="min-w-0 wrap-anywhere">{value}</dd>
            </div>
          ))}
          <div className="px-5 py-4">
            <dt className="sr-only">Text</dt>
            <dd className="leading-relaxed wrap-anywhere whitespace-pre-wrap">
              {email.body}
            </dd>
          </div>
        </dl>
        {email.decision === "approved" && delivery === "by_person" && (
          <SendYourself email={email} />
        )}
      </Card>
    </section>
  );
}

function outcomeOf(
  email: Email,
  hasFailed: boolean,
  delivery: Delivery,
): { title: string; icon: LucideIcon; color: string } {
  if (!email.decision) {
    return {
      title: "Email about a sample, not for sending",
      icon: Mail,
      color: "text-muted-foreground",
    };
  }
  if (email.decision === "rejected") {
    return {
      title: "Email rejected, not sent",
      icon: CircleX,
      color: "text-muted-foreground",
    };
  }
  if (delivery === "by_person") {
    return {
      title: "Send it from your own email app",
      icon: Mail,
      color: "text-info",
    };
  }
  if (delivery === "sample") {
    return {
      title: "Email approved, not sent because this was a sample",
      icon: CircleCheck,
      color: "text-muted-foreground",
    };
  }
  if (email.sent_at) {
    return {
      title: "Email sent to the test inbox",
      icon: MailCheck,
      color: "text-success",
    };
  }
  // A failed check can still have sent it (ADR 5).
  return hasFailed
    ? {
        title: "Email approved, but we could not confirm that it was sent",
        icon: CircleAlert,
        color: "text-warning",
      }
    : {
        title: "Email approved, not sent yet",
        icon: Clock,
        color: "text-info",
      };
}
