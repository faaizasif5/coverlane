"use client";

import "react-pdf/dist/Page/TextLayer.css";

import { useEffect, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";

import { Loading } from "@/components/notice";

import { type Evidence, useHighlight } from "./evidence";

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
      className="max-h-[60dvh] overflow-x-hidden overflow-y-auto rounded-lg border bg-muted outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50 lg:max-h-[calc(100dvh-6rem)]"
    >
      <Document
        file={url}
        suspense={false}
        loading={<Message />}
        error={
          <p role="alert" className="p-6 text-muted-foreground">
            The certificate could not be shown here. Try “Open PDF”, or reload
            the page in a moment.
          </p>
        }
        onLoadSuccess={({ numPages }) => setPageCount(numPages)}
        className="space-y-3"
      >
        {width !== undefined &&
          Array.from({ length: pageCount }, (_, index) => index + 1).map(
            (number) => (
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
            ),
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
