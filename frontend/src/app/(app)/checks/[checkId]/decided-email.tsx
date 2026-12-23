import { LocalTime } from "@/components/local-time";
import type { Email } from "@/lib/api/checks";

export function DecidedEmail({ email }: { email: Email }) {
  return (
    <section
      aria-labelledby="email"
      className="space-y-4 rounded-lg border bg-card p-6"
    >
      <div>
        <h2 id="email" className="font-medium">
          {title(email)}
        </h2>
        {email.sent_at ? (
          <LocalTime label="Sent" value={email.sent_at} />
        ) : (
          email.decided_at && (
            <LocalTime
              label={email.decision === "approved" ? "Approved" : "Rejected"}
              value={email.decided_at}
            />
          )
        )}
      </div>
      <dl className="space-y-2 text-sm">
        <div>
          <dt className="text-muted-foreground">To</dt>
          <dd className="break-words">{email.recipient}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Subject</dt>
          <dd className="break-words">{email.subject}</dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Text</dt>
          <dd className="break-words whitespace-pre-wrap">{email.body}</dd>
        </div>
      </dl>
    </section>
  );
}

function title(email: Email): string {
  if (email.decision === "rejected") return "Email rejected, not sent";
  return email.sent_at
    ? "Email sent to the test inbox"
    : "Email approved, not sent yet";
}
