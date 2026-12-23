const UNREADABLE =
  "The file could not be read. It may be damaged. Please upload a different file.";
const FILE_GONE =
  "The saved file can no longer be used. Please upload the certificate again.";
const BUSY = "The service that reads certificates is busy.";

const EXPLANATIONS: Record<string, string> = {
  too_large: "The file is too large. Please upload a smaller one.",
  too_long:
    "The document is too long to be a certificate. Please upload a different file.",
  encrypted:
    "The file is protected with a password. Please upload one without a password.",
  scanned:
    "This looks like a scan, which is not supported yet. Please upload the original PDF.",
  filled_form:
    "Filled-in PDF forms are not supported yet. Please upload a different file.",
  no_text: "The document has no text. Please upload a different file.",
  too_complex: UNREADABLE,
  unreadable: UNREADABLE,
  file_missing: FILE_GONE,
  file_changed: FILE_GONE,
  storage_unavailable: "The file could not be loaded.",
  rate_limited: BUSY,
  unavailable: BUSY,
};

/** Explains the API's fixed code for why a check failed, and what to do if a retry cannot help. */
export function explainFailure(reason: string | null): string {
  return (
    (reason && EXPLANATIONS[reason]) || "Something went wrong on our side."
  );
}
