export function CertificateUnavailable() {
  return (
    <p role="alert" className="p-6 text-muted-foreground">
      The certificate could not be shown here. Try “Open PDF”, or reload the
      page in a moment.
    </p>
  );
}
