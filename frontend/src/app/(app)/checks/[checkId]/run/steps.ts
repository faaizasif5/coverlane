import type { Run } from "@/lib/api/checks";

import { FAULTS, isWaitingAfterFault } from "./faults";

interface Stage {
  /** Any of these finishes it. */
  doneBy: string[];
  label: string;
  isAboutEmail?: true;
  /** Only the demo does this, and older checks of accounts (ADR 39). */
  isDecision?: true;
}

const SENDING = "Sending the email";
// People with an account send it themselves (ADR 35).
const GETTING_READY = "Getting the email ready to send";

const STAGES: Stage[] = [
  { doneBy: ["fields_extracted"], label: "Reading the certificate" },
  {
    doneBy: ["fields_confirmed", "fields_corrected"],
    label: "A person confirms the fields",
  },
  {
    doneBy: ["certificate_evaluated"],
    label: "Comparing with your requirements",
  },
  {
    doneBy: ["email_drafted"],
    label: "Writing an email to the vendor",
    isAboutEmail: true,
  },
  {
    doneBy: ["email_approved", "email_rejected"],
    label: "A person decides on the email",
    isAboutEmail: true,
    isDecision: true,
  },
  {
    doneBy: ["email_sent"],
    label: SENDING,
    isAboutEmail: true,
    isDecision: true,
  },
];

export function isFinished({ status }: Run): boolean {
  return status === "completed" || status === "failed";
}

/** What was done, or null for an event that only says what the run waits for. */
function describe(action: string, run: Run, isGuest: boolean): string | null {
  switch (action) {
    case "check_started":
      return run.sample ? "Sample check started" : "Certificate uploaded";
    case "fields_extracted":
      return "Certificate read";
    case "remarks_set_aside":
      return "Remarks set aside";
    case "fields_confirmed":
      return "Fields confirmed";
    case "fields_corrected":
      return `Fields confirmed, ${run.corrected_fields} corrected`;
    case "certificate_evaluated":
      return run.has_issues
        ? "Compared with your requirements, issues found"
        : "Compared with your requirements, no issues found, please review";
    case "email_drafted":
      return "Email written";
    case "email_edited":
      return "Email edited";
    case "email_approved":
      return "Email approved";
    case "email_rejected":
      return "Email rejected";
    case "email_sent":
      return isGuest ? "Email sent to the test inbox" : "Email ready to send";
    case "fault_happened":
      return run.fault && FAULTS[run.fault].happened;
    case "run_continued":
      return "Continued where it stopped";
    case "check_failed":
      return "Check failed";
    case "check_retried":
      return "Tried again";
    case "check_completed":
      return "Check finished";
    default:
      return null;
  }
}

// The time before any other step is mostly spent waiting, for a person or on purpose.
const AUTOMATIC = new Set([
  "fields_extracted",
  "certificate_evaluated",
  "email_drafted",
  "email_sent",
]);

type ListedStep = Run["steps"][number] & {
  label: string;
  /** Since the step before it, or null if that says nothing about the work. */
  msLater: number | null;
};

/** The steps that are worth showing. */
export function listSteps(run: Run, isGuest: boolean): ListedStep[] {
  const steps: ListedStep[] = [];
  for (const step of run.steps) {
    const label = describe(step.action, run, isGuest);
    if (!label) continue;
    const previous = steps.at(-1);
    steps.push({
      ...step,
      label,
      msLater:
        previous && AUTOMATIC.has(step.action)
          ? Date.parse(step.at) - Date.parse(previous.at)
          : null,
    });
  }
  return steps;
}

export function formatLater(ms: number): string {
  if (ms < 100) return "less than 0.1 seconds later";
  const seconds = ms / 1000;
  return seconds < 60
    ? `${seconds.toFixed(1)} seconds later`
    : `${Math.round(seconds / 60)} min later`;
}

/** What is left, starting with what happens now. Empty once the check has finished. */
export function remaining(run: Run, isGuest: boolean): string[] {
  if (run.status === "completed") return [];
  const left = stagesLeft(run, isGuest).map((label) =>
    label === SENDING && !isGuest ? GETTING_READY : label,
  );
  return run.fault && isWaitingAfterFault(run)
    ? [FAULTS[run.fault].waiting, ...left]
    : left;
}

function stagesLeft(run: Run, isGuest: boolean): string[] {
  const done = new Set(run.steps.map(({ action }) => action));
  const hasDecision = isGuest || done.has("approval_requested");
  const left = STAGES.filter(
    ({ doneBy, isDecision }) =>
      !doneBy.some((action) => done.has(action)) &&
      (hasDecision || !isDecision),
  );
  if (run.has_issues === null) {
    return [
      ...left.filter((stage) => !stage.isAboutEmail).map(({ label }) => label),
      "An email to the vendor, if issues are found",
    ];
  }
  // Without issues or an approval, nothing is written or sent.
  const nothingToSend = !run.has_issues || done.has("email_rejected");
  const labels = nothingToSend ? [] : left.map(({ label }) => label);
  return labels.length > 0 ? labels : ["Finishing the check"];
}
