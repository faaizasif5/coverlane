"use client";

import { ExternalLink } from "lucide-react";
import dynamic from "next/dynamic";

import { Loading } from "@/components/notice";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";

import { CertificateUnavailable } from "./certificate-unavailable";

// PDF.js works only in a browser. It is large, so only this screen loads it.
const CertificatePages = dynamic(
  () =>
    // The fields must still work if it cannot be loaded, or if the browser is too old for it.
    import("./certificate-pages").catch(() => ({
      default: CertificateUnavailable,
    })),
  {
    ssr: false,
    loading: () => (
      <div className="p-5">
        <Loading />
      </div>
    ),
  },
);

export function CertificatePanel({ checkId }: { checkId: string }) {
  const url = `/checks/${checkId}/certificate`;
  return (
    <section aria-labelledby="certificate">
      <Card className="overflow-hidden">
        <div className="flex h-12 items-center justify-between gap-4 border-b px-4">
          <CardTitle id="certificate">Certificate</CardTitle>
          <Button variant="ghost" size="sm" asChild>
            <a href={url} target="_blank" rel="noopener">
              <ExternalLink aria-hidden />
              Open PDF<span className="sr-only"> in a new tab</span>
            </a>
          </Button>
        </div>
        <CertificatePages url={url} />
      </Card>
    </section>
  );
}
