"use client";

import dynamic from "next/dynamic";

import { Loading } from "@/components/notice";
import { Button } from "@/components/ui/button";

import { CertificateUnavailable } from "./certificate-unavailable";

// PDF.js works only in a browser. It is large, so only this screen loads it.
const CertificatePages = dynamic(
  () =>
    // The fields must still work if it cannot be loaded, or if the browser is too old for it.
    import("./certificate-pages").catch(() => ({
      default: CertificateUnavailable,
    })),
  { ssr: false, loading: () => <Loading /> },
);

export function CertificatePanel({ checkId }: { checkId: string }) {
  const url = `/checks/${checkId}/certificate`;
  return (
    <section
      aria-labelledby="certificate"
      className="min-w-0 space-y-3 lg:sticky lg:top-4"
    >
      <div className="flex items-center justify-between gap-4">
        <h2 id="certificate" className="font-medium">
          Certificate
        </h2>
        <Button variant="outline" size="sm" asChild>
          <a href={url} target="_blank" rel="noopener">
            Open PDF<span className="sr-only"> in a new tab</span>
          </a>
        </Button>
      </div>
      <CertificatePages url={url} />
    </section>
  );
}
