import type { Run } from "@/lib/api/checks";
import type { Fault } from "@/lib/api/vendors";

interface Description {
  name: string;
  /** What the visitor will see. */
  promise: string;
  happened: string;
  waiting: string;
  recovered: string;
}

export const FAULTS: Record<Fault, Description> = {
  pdf_timeout: {
    name: "The PDF reader times out",
    promise: "The first try to read the certificate fails.",
    happened: "On purpose: the PDF reader timed out",
    waiting: "Waiting about 5 seconds before trying again",
    recovered:
      "The first try failed, so nothing was saved. Coverlane read the certificate again.",
  },
  damaged_reply: {
    name: "The AI’s reply is damaged",
    promise: "Half of the AI’s first reply is missing.",
    happened: "On purpose: half of the AI’s reply was cut off",
    waiting: "Waiting about 5 seconds before trying again",
    recovered:
      "Coverlane refused the damaged reply and saved nothing from it. Then it tried again.",
  },
  worker_crash: {
    name: "The worker crashes",
    promise: "The run is dropped just after the certificate was read.",
    happened: "On purpose: the worker dropped this run, as if it had crashed",
    waiting: "Waiting about 10 seconds until the run can be picked up again",
    recovered:
      "The fields were already saved, so the certificate was not read again. Only this run was stopped, not the whole worker.",
  },
  lost_email_reply: {
    name: "The email is sent, but the answer is lost",
    promise:
      "Confirm the fields and approve the email first. Then Coverlane cannot know if the email was sent.",
    happened: "On purpose: the email was sent, but the answer was lost",
    waiting: "Waiting about 5 seconds before sending it again",
    recovered:
      "Coverlane sent the email again with the same key, so the inbox knew it already.",
  },
};

export function isWaitingAfterFault(run: Run): boolean {
  return (
    run.status === "queued" &&
    has(run, "fault_happened") &&
    !has(run, "run_continued")
  );
}

export function hasRecovered(run: Run): boolean {
  if (!has(run, "run_continued")) return false;
  return run.fault === "lost_email_reply"
    ? has(run, "email_sent")
    : has(run, "confirmation_requested");
}

function has(run: Run, action: string): boolean {
  return run.steps.some((step) => step.action === action);
}
