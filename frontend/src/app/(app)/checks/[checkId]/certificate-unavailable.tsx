import { useEffect } from "react";

import { useHighlight } from "./evidence";

export function CertificateUnavailable() {
  const { setPdf } = useHighlight();
  // The sections then stop waiting for it.
  useEffect(() => setPdf(null), [setPdf]);
  return (
    <p role="alert" className="p-6 text-muted-foreground">
      The certificate could not be shown here. Try “Open PDF”, or reload the
      page in a moment.
    </p>
  );
}
