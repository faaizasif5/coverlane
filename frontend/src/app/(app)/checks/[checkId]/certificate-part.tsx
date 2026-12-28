"use client";

import { useEffect, useRef, useState } from "react";
import { Page } from "react-pdf";

import type { ReviewedField } from "@/lib/api/checks";

import { type Evidence, useHighlight } from "./evidence";
import {
  heightAt,
  Highlights,
  type PageSize,
  sharpness,
  visibleSize,
} from "./page-marks";

// A page in a narrower box would be too small to read, so a phone scrolls it sideways.
const NARROW = 480;
const READABLE = 640;

/**
 * A window onto the page of the certificate, right above the values to compare with it. It shows
 * the whole page if scrolled, so a wrong guess of the place hides nothing.
 */
export default function CertificatePart({
  title,
  fields,
  page,
  usualTop,
}: {
  title: string;
  fields: ReviewedField[];
  /** For when no place is known, with the usual place as a part of the page's height. */
  page: number;
  usualTop: number;
}) {
  const { pdf, shown, part } = useHighlight();
  const viewRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState<number>();
  const [isNear, setIsNear] = useState(false);
  const [size, setSize] = useState<PageSize>();

  const doubtful = fields.filter(({ status }) => status !== "found");
  const known = placesOf(doubtful);
  const focused = placesOf(fields).filter((place) => shown.includes(place));
  const marks = focused.length > 0 ? focused : known;
  const inView = withoutInsurer(
    marks.length > 0 ? marks : placesOf(fields),
    fields,
  );
  const number = inView[0]?.page ?? page;
  const target = around(inView.filter((place) => place.page === number));

  useEffect(() => {
    const view = viewRef.current;
    if (!view) return;
    const resized = new ResizeObserver(() => {
      // It has no width while a small screen hides it.
      const box = Math.floor(view.clientWidth);
      if (box > 0) setWidth(box < NARROW ? READABLE : box);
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

  const { left, top, right, bottom } = target ?? {};
  useEffect(() => {
    const view = viewRef.current;
    if (!view || !width || !size || view.clientWidth === 0) return;
    const scale = width / size.width;
    if (top === undefined || bottom === undefined) {
      view.scrollTo({ top: usualTop * heightAt(width, size), left: 0 });
      return;
    }
    const height = (bottom - top) * scale;
    const space = Math.max((view.clientHeight - height) / 2, 16);
    const isBeside =
      (left ?? 0) * scale < view.scrollLeft ||
      (right ?? 0) * scale > view.scrollLeft + view.clientWidth;
    view.scrollTo({
      top: top * scale - space,
      ...(isBeside && { left: (left ?? 0) * scale - 16 }),
    });
    // "part" runs this again once a small screen shows it.
  }, [left, top, right, bottom, width, size, usualTop, part]);

  if (pdf === null) return null;
  return (
    <div className="border-b">
      <div
        ref={viewRef}
        role="region"
        aria-label={`${title} on the certificate`}
        // Lets a keyboard scroll it.
        tabIndex={0}
        className="h-60 overflow-auto bg-muted outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
      >
        {pdf && width && isNear && (
          <div style={{ width, minHeight: size && heightAt(width, size) }}>
            <Page
              key={number}
              pdf={pdf}
              pageNumber={number}
              width={width}
              {...(size && { devicePixelRatio: sharpness(width, size) })}
              renderAnnotationLayer={false}
              // The whole certificate beside it has the text already.
              renderTextLayer={false}
              loading={null}
              error={null}
              onLoadSuccess={({ view, rotate }) =>
                setSize(visibleSize(view, rotate))
              }
            >
              <Highlights
                size={size}
                evidence={marks.filter((place) => place.page === number)}
                isPart
              />
            </Page>
          </div>
        )}
      </div>
      {known.length < doubtful.length && (
        <p className="border-t bg-muted/60 px-5 py-2 text-xs text-muted-foreground">
          The app does not know the exact place of every value. Scroll the
          picture to find it.
        </p>
      )}
    </div>
  );
}

function placesOf(fields: ReviewedField[]): Evidence[] {
  return fields.flatMap(({ evidence }) => (evidence ? [evidence] : []));
}

/** The insurers are listed far above the policies, so both do not fit into the window. */
function withoutInsurer(
  places: Evidence[],
  fields: ReviewedField[],
): Evidence[] {
  const others = places.filter(
    (place) =>
      !fields.some(
        ({ name, evidence }) => evidence === place && name.endsWith("_insurer"),
      ),
  );
  return others.length > 0 ? others : places;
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
