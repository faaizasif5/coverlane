const UNREADABLE = "The file could not be read. It may be damaged.";
const FILE_GONE = "The saved file can no longer be used.";
const BUSY = "The service that reads certificates is busy.";

const EXPLANATIONS: Record<string, string> = {
  too_large: "The file is too large.",
  too_long: "The document is too long to be a certificate.",
  encrypted: "The file is protected with a password.",
  scanned:
    "This looks like a scan. Scanned certificates are not supported yet.",
  filled_form: "Filled-in PDF forms are not supported yet.",
  no_text: "The document has no text.",
  too_complex: UNREADABLE,
  unreadable: UNREADABLE,
  file_missing: FILE_GONE,
  file_changed: FILE_GONE,
  storage_unavailable: "The file could not be loaded.",
  rate_limited: BUSY,
  unavailable: BUSY,
};

/** Explains the API's fixed code for why a check failed. */
export function explainFailure(reason: string | null): string {
  return (
    (reason && EXPLANATIONS[reason]) || "Something went wrong on our side."
  );
}
