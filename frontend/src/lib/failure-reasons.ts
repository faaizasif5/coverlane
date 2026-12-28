const UNREADABLE =
  "The file could not be read. It may be damaged. Please upload a different file.";
const FILE_GONE =
  "The saved file can no longer be used. Please upload the certificate again.";

// Each says what to do, because trying again cannot help.
const NEEDS_ANOTHER_FILE: Record<string, string> = {
  too_large: "The file is too large. Please upload a smaller one.",
  too_long:
    "The document has too many pages or too much text. Please upload only the certificate, without attachments.",
  encrypted:
    "The file is protected with a password. Please upload one without a password.",
  scanned:
    "This looks like a scan, which is not supported yet. Please upload the original PDF.",
  filled_form:
    "Filled-in PDF forms are not supported yet. Please upload a different file.",
  not_a_certificate:
    "This does not look like a certificate of liability insurance (ACORD 25). Please upload the certificate itself, not a policy or an invoice.",
  no_text: "The document has no text. Please upload a different file.",
  too_complex: UNREADABLE,
  unreadable: UNREADABLE,
  file_missing: FILE_GONE,
  file_changed: FILE_GONE,
};

const BUSY = "The service that reads certificates is busy.";

const CAN_PASS: Record<string, string> = {
  storage_unavailable: "The file could not be loaded.",
  rate_limited: BUSY,
  unavailable: BUSY,
  quota_used_up:
    "Today’s limit for reading certificates is used up. Please try again later.",
};

/** Explains the API's fixed code for why a check failed, and what to do if a retry is not possible. */
export function explainFailure({
  failure_reason: reason,
  can_retry,
}: {
  failure_reason: string | null;
  can_retry: boolean;
}): string {
  const needsAnotherFile = reason && NEEDS_ANOTHER_FILE[reason];
  if (needsAnotherFile) return needsAnotherFile;

  const explanation =
    (reason && CAN_PASS[reason]) || "Something went wrong on our side.";
  return can_retry
    ? explanation
    : `${explanation} This check was tried too often, so please start a new one.`;
}
