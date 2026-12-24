"use client";

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useMemo,
  useState,
} from "react";

import { Button } from "@/components/ui/button";
import type { FieldName, ReviewedField } from "@/lib/api/checks";

export type Evidence = NonNullable<ReviewedField["evidence"]>;

/** The part that a small screen shows. A large one always shows both. */
export type Part = "document" | "work";

interface State {
  shown: Evidence[];
  isRequested: boolean;
  part: Part;
}

interface Highlight extends State {
  /** Marks where the document states these fields, or nothing if it states none. */
  show: (names: FieldName[]) => void;
  /** Also brings the document into view, which a small screen may have hidden. */
  bringIntoView: (names: FieldName[]) => void;
  evidenceFor: (names: FieldName[]) => Evidence[];
  open: (part: Part) => void;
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
  children,
}: {
  fields: ReviewedField[];
  children: ReactNode;
}) {
  const [state, setState] = useState<State>({
    shown: [],
    isRequested: false,
    part: "work",
  });
  const evidenceFor = useCallback(
    (names: FieldName[]) =>
      fields.flatMap(({ name, evidence }) =>
        evidence && names.includes(name) ? [evidence] : [],
      ),
    [fields],
  );
  const highlight = useMemo(
    () => ({
      ...state,
      evidenceFor,
      show: (names: FieldName[]) =>
        setState((current) => ({
          ...current,
          shown: evidenceFor(names),
          isRequested: false,
        })),
      bringIntoView: (names: FieldName[]) =>
        setState({
          shown: evidenceFor(names),
          isRequested: true,
          part: "document",
        }),
      open: (part: Part) =>
        setState((current) => ({ ...current, part, isRequested: false })),
    }),
    [state, evidenceFor],
  );
  return <HighlightContext value={highlight}>{children}</HighlightContext>;
}

/** Shows nothing if the document states none of the fields. */
export function ShowEvidenceButton({
  names,
  about,
}: {
  names: FieldName[];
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
