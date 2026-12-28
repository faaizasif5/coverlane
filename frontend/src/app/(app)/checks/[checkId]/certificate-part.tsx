import dynamic from "next/dynamic";
import type { ComponentProps } from "react";
import { cn } from "cn";

import type { ReviewedField } from "@/lib/api/checks";

import { type Evidence, useHighlight } from "./evidence";
import type { default as Window } from "./page-window";

// Only a browser can draw it, and only checks with doubts need it.
const PageWindow = dynamic(
  () => import("./page-window").catch(() => ({ default: () => null })),
  { ssr: false },
);

// In points on the page. Each small window shows a little more than this.
const TALLEST = 90;

/**
 * On a small screen, shows where the certificate states the values that need a look, right above
 * them. Values that are far apart, such as both names, get a window each. A large screen has the
 * whole certificate beside them, which goes to the same places.
 */
export function CertificatePart({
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
  const { pdf } = useHighlight();
  const doubtful = fields.filter(({ status }) => status !== "found");
  const known = placesOf(doubtful);
  const parts = splitUp(known);
  // The policy's other values are near it.
  const others = placesOf(
    fields.filter(({ name }) => !name.endsWith("_insurer")),
  );
  if (pdf === null) return null;
  return (
    <>
      {known.length < doubtful.length && (
        <p className="border-b bg-muted/60 px-5 py-2 text-xs text-muted-foreground max-lg:hidden">
          The app does not know the exact place of every value. Find it in the
          document.
        </p>
      )}
      <div className="@container divide-y border-b lg:hidden">
        {parts.length > 0 ? (
          parts.map((marks, index) => (
            <Place
              key={index}
              label={
                parts.length === 1
                  ? `${title} on the certificate`
                  : `${title} on the certificate, part ${index + 1} of ${parts.length}`
              }
              marks={marks}
              target={marks}
              page={page}
              usualTop={usualTop}
              isSmall={parts.length > 1}
            />
          ))
        ) : (
          <Place
            label={`${title} on the certificate`}
            marks={[]}
            target={others}
            page={page}
            usualTop={usualTop}
            isSmall={false}
          />
        )}
        <p className="bg-muted/60 px-5 py-2 text-xs text-muted-foreground @min-[480px]:hidden">
          Scroll the picture sideways to see the rest of the row.
        </p>
        {known.length < doubtful.length && (
          <p className="bg-muted/60 px-5 py-2 text-xs text-muted-foreground">
            The app does not know the exact place of every value. Scroll the
            picture to find it.
            {pdf &&
              pdf.numPages > 1 &&
              ` It shows page ${known[0]?.page ?? others[0]?.page ?? page} of ${pdf.numPages}, so also look at the whole certificate.`}
          </p>
        )}
      </div>
    </>
  );
}

/** Has its height from the start, so that the fields below never move while it loads. */
function Place({
  isSmall,
  ...props
}: ComponentProps<typeof Window> & { isSmall: boolean }) {
  return (
    <div className={cn("bg-muted", isSmall ? "h-32" : "h-60")}>
      <PageWindow {...props} />
    </div>
  );
}

function placesOf(fields: ReviewedField[]): Evidence[] {
  return fields.flatMap(({ evidence }) => (evidence ? [evidence] : []));
}

/** Puts places together that fit into one window. */
function splitUp(places: Evidence[]): Evidence[][] {
  const parts: Evidence[][] = [];
  const sorted = places.toSorted(
    (a, b) => a.page - b.page || a.box.top - b.box.top,
  );
  for (const place of sorted) {
    const part = parts.at(-1);
    const first = part?.[0];
    const fits =
      first?.page === place.page && place.box.bottom - first.box.top < TALLEST;
    if (part && fits) part.push(place);
    else parts.push([place]);
  }
  return parts;
}
