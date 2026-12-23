"use client";

import "react-pdf/dist/Page/TextLayer.css";

import { useEffect, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";

import { Loading } from "@/components/notice";

import { CertificateUnavailable } from "./certificate-unavailable";
import { type Evidence, useHighlight } from "./evidence";

// What our reader accepts. Drawing every page of a longer file could freeze the browser.
const MAX_PAGES = 5;

// Image decoders, fonts and color profiles that some files need. Without them, PDF.js leaves out
// what it cannot draw. scripts/copy-pdfjs-assets.mjs puts them there.
const ASSETS = {
  wasmUrl: "/pdfjs/wasm/",
  iccUrl: "/pdfjs/iccs/",
  cMapUrl: "/pdfjs/cmaps/",
  standardFontDataUrl: "/pdfjs/standard_fonts/",
};

// Has to be set in the file that draws the pages.
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

/** The size of a page in points, as our own reader measures it. */
interface PageSize {
  width: number;
  height: number;
}

export default function CertificatePages({ url }: { url: string }) {
  const { shown, isRequested } = useHighlight();
  const containerRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState<number>();
  const [pageCount, setPageCount] = useState(0);
  const [sizes, setSizes] = useState<Record<number, PageSize>>({});

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const observer = new ResizeObserver(() =>
      setWidth(Math.floor(container.clientWidth)),
    );
    observer.observe(container);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    const container = containerRef.current;
    const mark = container?.querySelector("[data-evidence]");
    if (!container || !mark) return;
    // Scrolls only the document, so the field being edited stays where it is.
    const distance =
      mark.getBoundingClientRect().top - container.getBoundingClientRect().top;
    const behavior = matchMedia("(prefers-reduced-motion: reduce)").matches
      ? "auto"
      : "smooth";
    container.scrollTo({
      top: container.scrollTop + distance - container.clientHeight / 3,
      behavior,
    });
    if (isRequested) container.scrollIntoView({ block: "nearest", behavior });
    // The sizes, because a mark appears only once its page has loaded.
  }, [shown, isRequested, sizes]);

  return (
    <div
      ref={containerRef}
      role="region"
      aria-label="Pages of the certificate"
      // Lets a keyboard scroll it.
      tabIndex={0}
      className="max-h-[60dvh] [scrollbar-gutter:stable] overflow-x-hidden overflow-y-auto rounded-lg border bg-muted outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 lg:max-h-[calc(100dvh-6rem)]"
    >
      <Document
        file={url}
        options={ASSETS}
        // Shows the error below. Otherwise the browser would ask for the password.
        onPassword={() => {
          throw new Error("Protected with a password");
        }}
        suspense={false}
        loading={<Message />}
        error={<CertificateUnavailable />}
        onLoadSuccess={({ numPages }) => setPageCount(numPages)}
        className="space-y-3"
      >
        {width !== undefined &&
          Array.from(
            { length: Math.min(pageCount, MAX_PAGES) },
            (_, index) => index + 1,
          ).map((number) => (
            <Page
              key={number}
              pageNumber={number}
              width={width}
              // Links and forms in the document stay inactive.
              renderAnnotationLayer={false}
              loading={<Message />}
              onLoadSuccess={({ view, rotate }) =>
                setSizes((known) => ({
                  ...known,
                  [number]: visibleSize(view, rotate),
                }))
              }
            >
              <Highlights
                size={sizes[number]}
                evidence={shown.filter(({ page }) => page === number)}
              />
            </Page>
          ))}
        {pageCount > MAX_PAGES && (
          <p className="p-6 text-muted-foreground">
            Only the first {MAX_PAGES} of {pageCount} pages are shown here.
            “Open PDF” shows them all.
          </p>
        )}
      </Document>
    </div>
  );
}

function Message() {
  return (
    <div className="p-6">
      <Loading />
    </div>
  );
}

function visibleSize(view: number[], rotate: number): PageSize {
  const [left = 0, bottom = 0, right = 0, top = 0] = view;
  const [width, height] = [right - left, top - bottom];
  return rotate % 180 === 0
    ? { width, height }
    : { width: height, height: width };
}

function Highlights({
  size,
  evidence,
}: {
  size: PageSize | undefined;
  evidence: Evidence[];
}) {
  if (!size) return null;
  const percent = (part: number, whole: number) => `${(part / whole) * 100}%`;
  return evidence.map(({ box }) => (
    <div
      key={`${box.left} ${box.top}`}
      data-evidence
      className="pointer-events-none absolute z-10 -m-1 box-content rounded-sm border-2 border-primary bg-primary/20 p-0.5 mix-blend-multiply"
      style={{
        left: percent(box.left, size.width),
        top: percent(box.top, size.height),
        width: percent(box.right - box.left, size.width),
        height: percent(box.bottom - box.top, size.height),
      }}
    />
  ));
}
