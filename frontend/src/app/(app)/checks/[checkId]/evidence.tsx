"use client";

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useMemo,
  useState,
} from "react";
import type { PDFDocumentProxy } from "pdfjs-dist";

import { Button } from "@/components/ui/button";
import type { FieldName, ReviewedField } from "@/lib/api/checks";
import { REMARKS } from "@/lib/fields";

export type Evidence = NonNullable<ReviewedField["evidence"]>;

/** A field, or the remarks that the person is asked about. */
type Name = FieldName | typeof REMARKS;

/** The part that a small screen shows. A large one always shows both. */
export type Part = "document" | "work";

interface State {
  shown: Evidence[];
  isRequested: boolean;
  part: Part;
}

interface Highlight extends State {
  /** Marks where the document states these, or nothing if it states none. */
  show: (names: Name[]) => void;
  /** Also brings the document into view, which a small screen may have hidden. */
  bringIntoView: (names: Name[]) => void;
  evidenceFor: (names: Name[]) => Evidence[];
  open: (part: Part) => void;
  /** The certificate, or null if it cannot be shown. Undefined while it loads. */
  pdf: PDFDocumentProxy | null | undefined;
  setPdf: (pdf: PDFDocumentProxy | null) => void;
}

const HighlightContext = createContext<Highlight | null>(null);

export function useHighlight(): Highlight {
  const highlight = useContext(HighlightContext);
  if (!highlight) throw new Error("Not inside a HighlightProvider");
  return highlight;
}

/** Connects the fields and findings on one side to the document on the other. */
export function HighlightProvider({
  fields,
  remarks,
  children,
}: {
  fields: ReviewedField[];
  remarks: Evidence[];
  children: ReactNode;
}) {
  const [state, setState] = useState<State>({
    shown: [],
    isRequested: false,
    part: "work",
  });
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>();
  const evidenceFor = useCallback(
    (names: Name[]) => [
      ...(names.includes(REMARKS) ? remarks : []),
      ...fields.flatMap(({ name, evidence }) =>
        evidence && names.includes(name) ? [evidence] : [],
      ),
    ],
    [fields, remarks],
  );
  const highlight = useMemo(
    () => ({
      ...state,
      pdf,
      setPdf,
      evidenceFor,
      show: (names: Name[]) =>
        setState((current) => ({
          ...current,
          shown: evidenceFor(names),
          isRequested: false,
        })),
      bringIntoView: (names: Name[]) =>
        setState({
          shown: evidenceFor(names),
          isRequested: true,
          part: "document",
        }),
      open: (part: Part) =>
        setState((current) => ({ ...current, part, isRequested: false })),
    }),
    [state, pdf, evidenceFor],
  );
  return <HighlightContext value={highlight}>{children}</HighlightContext>;
}

/** Shows nothing if the document states none of the fields. */
export function ShowEvidenceButton({
  names,
  about,
}: {
  names: Name[];
  about: string;
}) {
  const { bringIntoView, evidenceFor } = useHighlight();
  const pages = [...new Set(evidenceFor(names).map(({ page }) => page))];
  if (pages.length === 0) return null;
  return (
    <Button
      type="button"
      variant="link"
      size="xs"
      className="px-0"
      onClick={() => bringIntoView(names)}
    >
      Show on page {pages.join(" and ")}
      <span className="sr-only">: {about}</span>
    </Button>
  );
}
