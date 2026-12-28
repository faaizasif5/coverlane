"use client";

import { FileText, ListChecks } from "lucide-react";
import { type ReactNode, useLayoutEffect, useRef } from "react";
import { cn } from "cn";

import { type Part, useHighlight } from "./evidence";

const WORK_ID = "work";

/** Keeps the keyboard's place once a form is done, because the result replaces it. */
export function focusWork() {
  const work = document.getElementById(WORK_ID);
  if (work?.contains(document.activeElement)) work.focus();
}

/** The same, and shows the page from its top, where the result of a long form starts. */
export function startAtTop() {
  focusWork();
  window.scrollTo(0, 0);
}

/**
 * The document next to the work on it. A small screen shows one of them and only hides the other,
 * so nothing that was typed or drawn is lost.
 */
export function Workspace({
  certificate,
  workLabel,
  children,
}: {
  certificate: ReactNode;
  workLabel: string;
  children: ReactNode;
}) {
  const { part, open } = useHighlight();
  const rootRef = useRef<HTMLDivElement>(null);
  // Where the work was left. The document is shorter, so the browser loses the place.
  const workTop = useRef(0);
  const shownPart = useRef<Part>(part);

  useLayoutEffect(() => {
    if (shownPart.current === part) return;
    shownPart.current = part;
    // A large screen has no switch, so nothing moved there.
    if (matchMedia("(width >= 64rem)").matches) return;
    const root = rootRef.current;
    if (!root) return;
    window.scrollTo({
      top:
        part === "work"
          ? workTop.current
          : window.scrollY + root.getBoundingClientRect().top,
    });
    // The control that led to the document is now hidden, and the focus would be lost.
    root
      .querySelector<HTMLElement>("[aria-pressed=true]")
      ?.focus({ preventScroll: true });
  }, [part]);

  const parts = [
    { id: "work", label: workLabel, icon: ListChecks },
    { id: "document", label: "Document", icon: FileText },
  ] as const;
  return (
    <div
      ref={rootRef}
      // Every switch starts with a click in here. Afterwards, it is too late to look.
      onClickCapture={() => {
        if (part === "work") workTop.current = window.scrollY;
      }}
    >
      <div
        role="group"
        aria-label="Show"
        className="sticky top-0 z-20 -mx-4 mb-5 grid grid-cols-2 gap-1 border-y bg-background px-4 py-2 sm:-mx-6 sm:px-6 lg:hidden"
      >
        {parts.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            aria-pressed={part === id}
            onClick={() => open(id)}
            className={cn(
              "inline-flex h-9 items-center justify-center gap-2 rounded-md text-sm font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring",
              part === id
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-accent",
            )}
          >
            <Icon aria-hidden className="size-4" />
            {label}
          </button>
        ))}
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,11fr)_minmax(0,10fr)]">
        <div
          className={cn(
            "min-w-0 lg:sticky lg:top-4",
            part !== "document" && "max-lg:hidden",
          )}
        >
          {certificate}
        </div>
        <div
          id={WORK_ID}
          tabIndex={-1}
          className={cn(
            "min-w-0 outline-none",
            part !== "work" && "max-lg:hidden",
          )}
        >
          {children}
        </div>
      </div>
    </div>
  );
}
