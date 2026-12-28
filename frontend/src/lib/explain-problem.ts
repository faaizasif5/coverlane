import type { ApiProblem } from "@/lib/api/client";

export interface ActionResult {
  error?: string;
}

const EXPLANATIONS: Record<string, string> = {
  not_found: "This no longer exists.",
  no_requirements:
    "Your organization has no requirements to check a certificate against.",
  not_a_pdf: "This is not a PDF. Choose a certificate in PDF format.",
  file_too_large: "The file is larger than 4 MB.",
  // The number is a setting of the API, and the form shows it.
  upload_limit:
    "You have used all of today’s uploads. You can upload again tomorrow.",
  sample_limit:
    "You have checked 20 samples today. You can check more tomorrow.",
  not_for_guests: "The demo works with samples only. Sign in to do this.",
  guests_only: "Samples are only in the demo.",
  break_it_off: "Checks cannot be broken on purpose here.",
  demo_full: "Many people are trying the demo. Please try again later.",
  check_running:
    "A certificate is being read right now. Please try again in a minute.",
  cannot_retry: "This check cannot be tried again.",
  not_waiting: "Someone has already done this.",
  email_changed: "The email has changed. Please reload the page.",
  invalid_fields:
    "Some values are not valid or not compared yet. Check that names have at most 200 characters, and confirm each section with a value marked “Please check”.",
};

/** Whether the API refused what was typed, and nothing else went wrong. */
export function isInvalid(problem: ApiProblem): boolean {
  return problem.status === "refused" && problem.code === "invalid_request";
}

/** Explains why the API could not do something. What was invalid depends on the form. */
export function explain(problem: ApiProblem, invalidRequest?: string): string {
  if (problem.status === "refused") {
    const explanation =
      problem.code === "invalid_request"
        ? invalidRequest
        : EXPLANATIONS[problem.code];
    if (explanation) return explanation;
  }
  return "This did not work. Please try again in a moment.";
}

export const BOT_CHECK_FAILED =
  "We could not check that you are not a bot. Please try again, or turn off anything that blocks challenges.cloudflare.com.";

export const NAME_NEEDED =
  "Enter a company name of up to 200 characters, without tabs.";

export const EMAIL_NEEDED =
  "Enter one email address, such as office@example.com.";
