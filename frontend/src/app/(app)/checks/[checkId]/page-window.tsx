"use client";

import { useEffect, useRef, useState } from "react";
import { Page } from "react-pdf";

import { type Evidence, useHighlight } from "./evidence";
import {
  heightAt,
  Highlights,
  type PageSize,
  sharpness,
  visibleSize,
} from "./page-marks";

// In pixels. A page in a narrower box would be too small to read, so it is scrolled sideways there.
// certificate-part.tsx says so at the same width.
const NARROW = 480;
const READABLE = 640;

/** A window onto one page. All of the page is there if a person scrolls it. */
export default function PageWindow({
  label,
  marks,
  target,
  page,
  usualTop,
}: {
  label: string;
  marks: Evidence[];
  /** What to scroll to. */
  target: Evidence[];
  page: number;
  usualTop: number;
}) {
  const { pdf, shown, part } = useHighlight();
  const viewRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState<number>();
  const [isNear, setIsNear] = useState(false);
  const [size, setSize] = useState<PageSize>();
  const [hasFailed, setHasFailed] = useState(false);

  const number = target[0]?.page ?? page;
  const focused = marks.filter((place) => shown.includes(place));
  const goal = around(focused.length > 0 ? focused : target);

  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    const resized = new ResizeObserver(() => {
      // It has no width while a small screen hides it.
      const box = Math.floor(view.clientWidth);
      if (box > 0) setWidth(view.offsetWidth < NARROW ? READABLE : box);
    });
    // Drawing every section's page at once would make a phone wait.
    const near = new IntersectionObserver(
      ([entry]) => entry?.isIntersecting && setIsNear(true),
      { rootMargin: "400px" },
    );
    resized.observe(view);
    near.observe(view);
    return () => {
      resized.disconnect();
      near.disconnect();
    };
  }, []);

  const { left, top, right, bottom } = goal ?? {};
  const isAbout = focused.length > 0;
  const lastShown = useRef(shown);
  useEffect(() => {
    const view = viewRef.current;
    const isNews = lastShown.current !== shown;
    lastShown.current = shown;
    // The person may have scrolled to a place that the app does not know, and types what it says.
    if (isNews && !isAbout) return;
    if (!view || !width || !size || view.clientWidth === 0) return;
    if (
      left === undefined ||
      top === undefined ||
      right === undefined ||
      bottom === undefined
    ) {
      view.scrollTo({ top: usualTop * heightAt(width, size), left: 0 });
      return;
    }
    const scale = width / size.width;
    const space = (view.clientHeight - (bottom - top) * scale) / 2;
    const isBeside =
      left * scale < view.scrollLeft ||
      right * scale > view.scrollLeft + view.clientWidth;
    view.scrollTo({
      top: top * scale - Math.max(space, 16),
      ...(isBeside && { left: left * scale - 16 }),
    });
    // "part" runs this again once a small screen shows it, and "shown" once a field is chosen,
    // because a person can have scrolled it away.
  }, [left, top, right, bottom, width, size, usualTop, part, shown, isAbout]);

  if (hasFailed) {
    return (
      <p className="px-5 py-3 text-sm text-muted-foreground">
        This part could not be shown. Compare the values with “Open PDF”.
      </p>
    );
  }
  return (
    <div
      ref={viewRef}
      role="region"
      aria-label={label}
      // Lets a keyboard scroll it.
      tabIndex={0}
      className="h-full overflow-auto outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
    >
      {pdf && width && isNear && (
        <div style={{ width, minHeight: size && heightAt(width, size) }}>
          <Page
            key={number}
            pdf={pdf}
            pageNumber={number}
            width={width}
            {...(size && { devicePixelRatio: sharpness(width, size) })}
            // Otherwise a page that fails would take the whole form with it.
            suspense={false}
            renderAnnotationLayer={false}
            // The whole certificate beside it has the text already.
            renderTextLayer={false}
            loading={null}
            error={null}
            onLoadSuccess={({ view, rotate }) =>
              setSize(visibleSize(view, rotate))
            }
            onLoadError={() => setHasFailed(true)}
            onRenderError={() => setHasFailed(true)}
          >
            <Highlights
              size={size}
              evidence={focused.length > 0 ? focused : marks}
              isPart
            />
          </Page>
        </div>
      )}
    </div>
  );
}

function around(places: Evidence[]): Evidence["box"] | undefined {
  if (places.length === 0) return undefined;
  const boxes = places.map(({ box }) => box);
  return {
    left: Math.min(...boxes.map(({ left }) => left)),
    top: Math.min(...boxes.map(({ top }) => top)),
    right: Math.max(...boxes.map(({ right }) => right)),
    bottom: Math.max(...boxes.map(({ bottom }) => bottom)),
  };
}
