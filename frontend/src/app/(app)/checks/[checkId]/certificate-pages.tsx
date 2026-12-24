"use client";

import "react-pdf/dist/Page/TextLayer.css";

import {
  ChevronDown,
  ChevronUp,
  type LucideIcon,
  Minus,
  MoveHorizontal,
  Plus,
} from "lucide-react";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";

import { Loading } from "@/components/notice";
import { Button } from "@/components/ui/button";

import { CertificateUnavailable } from "./certificate-unavailable";
import { type Evidence, useHighlight } from "./evidence";

// What our reader accepts. Drawing every page of a longer file could freeze the browser.
const MAX_PAGES = 5;

// In percent of the width that fits.
const ZOOMS = [50, 75, 100, 125, 150, 200];
const FITS = 100;

// A sharp, enlarged page has many of them, and five pages would use too much memory.
const MAX_PIXELS = 4_000_000;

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
  const { shown, isRequested, part } = useHighlight();
  const containerRef = useRef<HTMLDivElement>(null);
  const [fittingWidth, setFittingWidth] = useState<number>();
  const [zoom, setZoom] = useState(FITS);
  const [pageCount, setPageCount] = useState(0);
  const [current, setCurrent] = useState(1);
  const [sizes, setSizes] = useState<Record<number, PageSize>>({});
  const pages = Array.from(
    { length: Math.min(pageCount, MAX_PAGES) },
    (_, index) => index + 1,
  );

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const observer = new ResizeObserver(() => {
      // It has no width while a small screen hides it. The pages then stay as they are.
      const width = Math.floor(container.clientWidth);
      if (width > 0) setFittingWidth(width);
    });
    observer.observe(container);
    return () => observer.disconnect();
  }, []);

  // Another zoom keeps the middle of the view where it is.
  const middle = useRef({ x: 0.5, y: 0 });
  useLayoutEffect(() => {
    const container = containerRef.current;
    if (!container) return;
    const { scrollWidth, scrollHeight, clientWidth, clientHeight } = container;
    container.scrollTo({
      left: middle.current.x * scrollWidth - clientWidth / 2,
      top: middle.current.y * scrollHeight - clientHeight / 2,
    });
  }, [zoom]);

  useEffect(() => {
    const container = containerRef.current;
    const mark = container?.querySelector("[data-evidence]");
    // Nothing can scroll while it is hidden. "part" runs this again once it is not.
    if (!container || !mark || container.clientWidth === 0) return;
    // Scrolls only the document, so the field being edited stays where it is.
    const marked = mark.getBoundingClientRect();
    const view = container.getBoundingClientRect();
    const isBeside = marked.left < view.left || marked.right > view.right;
    const behavior = matchMedia("(prefers-reduced-motion: reduce)").matches
      ? "auto"
      : "smooth";
    container.scrollTo({
      top:
        container.scrollTop +
        marked.top -
        view.top -
        container.clientHeight / 3,
      left: isBeside
        ? container.scrollLeft + marked.left - view.left - 24
        : container.scrollLeft,
      behavior,
    });
    if (isRequested) container.scrollIntoView({ block: "nearest", behavior });
    // The sizes, because a mark appears only once its page has loaded.
  }, [shown, isRequested, sizes, part]);

  function changeZoom(next: number) {
    const container = containerRef.current;
    if (container) {
      const { scrollLeft, scrollTop, clientWidth, clientHeight } = container;
      middle.current = {
        x: (scrollLeft + clientWidth / 2) / container.scrollWidth,
        y: (scrollTop + clientHeight / 2) / container.scrollHeight,
      };
    }
    setZoom(next);
  }

  // A button's page counts as the current one, even if the document cannot scroll that far.
  const isScrolledByButton = useRef(false);

  function findCurrent() {
    if (isScrolledByButton.current) {
      isScrolledByButton.current = false;
      return;
    }
    const container = containerRef.current;
    if (!container) return;
    const { top } = container.getBoundingClientRect();
    // The first page of which at least half is still in view.
    const index = pagesIn(container).findIndex((page) => {
      const box = page.getBoundingClientRect();
      return box.top + box.height / 2 > top;
    });
    if (index >= 0) setCurrent(index + 1);
  }

  function goTo(number: number) {
    const container = containerRef.current;
    const page = container && pagesIn(container)[number - 1];
    if (!container || !page) return;
    const before = container.scrollTop;
    container.scrollTo({
      top:
        before +
        page.getBoundingClientRect().top -
        container.getBoundingClientRect().top,
    });
    isScrolledByButton.current = container.scrollTop !== before;
    setCurrent(number);
  }

  const width = fittingWidth && Math.floor((fittingWidth * zoom) / FITS);
  const smaller = ZOOMS.findLast((step) => step < zoom);
  const larger = ZOOMS.find((step) => step > zoom);
  return (
    <>
      {pageCount > 0 && (
        <div
          role="group"
          aria-label="Document view"
          className="flex min-h-11 flex-wrap items-center justify-between gap-x-4 border-b bg-muted/60 px-2 py-1 text-sm"
        >
          <div className="flex items-center gap-0.5">
            <Tool
              label="Previous page"
              icon={ChevronUp}
              onClick={() => goTo(current - 1)}
              disabled={current <= 1}
            />
            <Tool
              label="Next page"
              icon={ChevronDown}
              onClick={() => goTo(current + 1)}
              disabled={current >= pages.length}
            />
            <span className="px-1.5 whitespace-nowrap text-muted-foreground tabular-nums">
              Page {current} of {pageCount}
            </span>
          </div>
          <div className="flex items-center gap-0.5">
            <Tool
              label="Zoom out"
              icon={Minus}
              onClick={() => smaller && changeZoom(smaller)}
              disabled={!smaller}
            />
            <span className="w-11 text-center text-muted-foreground tabular-nums">
              {zoom}%
            </span>
            <Tool
              label="Zoom in"
              icon={Plus}
              onClick={() => larger && changeZoom(larger)}
              disabled={!larger}
            />
            <Tool
              label="Fit width"
              icon={MoveHorizontal}
              onClick={() => changeZoom(FITS)}
              disabled={zoom === FITS}
            />
          </div>
        </div>
      )}
      <div
        ref={containerRef}
        role="region"
        aria-label="Pages of the certificate"
        // Lets a keyboard scroll it.
        tabIndex={0}
        onScroll={findCurrent}
        className="max-h-[calc(100dvh-12rem)] [scrollbar-gutter:stable_both-edges] overflow-auto bg-muted outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset lg:max-h-[calc(100dvh-8.5rem)]"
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
          className="w-fit min-w-full space-y-3"
        >
          {width !== undefined &&
            pages.map((number) => {
              const size = sizes[number];
              return (
                // Has its size before the page is drawn again, so the view stays in its place.
                <div
                  key={number}
                  data-page
                  className="mx-auto"
                  style={{ width, minHeight: size && heightAt(width, size) }}
                >
                  <Page
                    pageNumber={number}
                    width={width}
                    {...(size && { devicePixelRatio: sharpness(width, size) })}
                    // Links and forms in the document stay inactive.
                    renderAnnotationLayer={false}
                    loading={<Message />}
                    onLoadSuccess={({ view, rotate }) =>
                      // Also called after each zoom. Only a new page may scroll to its mark.
                      setSizes((known) =>
                        known[number]
                          ? known
                          : { ...known, [number]: visibleSize(view, rotate) },
                      )
                    }
                  >
                    <Highlights
                      size={size}
                      evidence={shown.filter(({ page }) => page === number)}
                    />
                  </Page>
                </div>
              );
            })}
          {pageCount > MAX_PAGES && (
            <p className="p-6 text-muted-foreground">
              Only the first {MAX_PAGES} of {pageCount} pages are shown here.
              “Open PDF” shows them all.
            </p>
          )}
        </Document>
      </div>
    </>
  );
}

function Tool({
  label,
  icon: Icon,
  onClick,
  disabled,
}: {
  label: string;
  icon: LucideIcon;
  onClick: () => void;
  disabled: boolean;
}) {
  return (
    <Button
      type="button"
      variant="ghost"
      size="icon-sm"
      title={label}
      onClick={() => !disabled && onClick()}
      // Not "disabled", which would take the focus away from a keyboard user at the last step.
      aria-disabled={disabled}
      className="aria-disabled:cursor-default aria-disabled:opacity-40 aria-disabled:hover:bg-transparent"
    >
      <Icon aria-hidden />
      <span className="sr-only">{label}</span>
    </Button>
  );
}

function Message() {
  return (
    <div className="p-6">
      <Loading />
    </div>
  );
}

function pagesIn(container: HTMLElement): HTMLElement[] {
  return [...container.querySelectorAll<HTMLElement>("[data-page]")];
}

function heightAt(width: number, size: PageSize): number {
  return Math.floor((width * size.height) / size.width);
}

/** As sharp as the screen allows, unless the page is too large for that. */
function sharpness(width: number, size: PageSize): number {
  return Math.min(
    window.devicePixelRatio,
    Math.sqrt(MAX_PIXELS / (width * heightAt(width, size))),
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
      className="pointer-events-none absolute z-10 -m-1 box-content rounded-sm border-2 border-teal bg-teal/20 p-0.5 mix-blend-multiply"
      style={{
        left: percent(box.left, size.width),
        top: percent(box.top, size.height),
        width: percent(box.right - box.left, size.width),
        height: percent(box.bottom - box.top, size.height),
      }}
    />
  ));
}
