"use client";

import { REMARKS } from "@/lib/fields";

import { type Evidence, ShowEvidenceButton, useHighlight } from "./evidence";

/** Asks once about text with a date or an amount that nothing explains (ADR 32). */
export function RemarksQuestion({
  places,
  changeNothing,
  error,
  onAnswer,
}: {
  places: Evidence[];
  /** Null without an answer. */
  changeNothing: boolean | null;
  error: string | undefined;
  onAnswer: (changeNothing: boolean) => void;
}) {
  const { show } = useHighlight();
  const isOne = places.length === 1;
  const answers = [
    { isNo: true, label: "No, it is about something else" },
    { isNo: false, label: "Yes, or I’m not sure" },
  ];
  return (
    <fieldset
      role="radiogroup"
      aria-invalid={Boolean(error)}
      // Includes the text, because the focus can go right to the answers.
      aria-describedby={`remarks-text remarks-about ${error ? "remarks-error" : ""}`}
      className="rounded-lg border bg-card"
    >
      <legend className="float-left w-full border-b px-5 py-3 text-sm font-semibold">
        {isOne ? "Does this text" : "Do these texts"} change or add a date or
        limit of the policies below?
      </legend>
      <div className="clear-both space-y-4 p-5 text-sm">
        <ul id="remarks-text" className="space-y-2">
          {places.map(({ quote }, index) => (
            <li key={index} className="border-l-2 pl-3 wrap-anywhere">
              “{quote}”
            </li>
          ))}
        </ul>
        <div>
          <p id="remarks-about" className="text-muted-foreground">
            The app cannot tell what {isOne ? "it is" : "they are"} about. Read{" "}
            {isOne ? "it" : "them"} on the certificate, with the lines around{" "}
            {isOne ? "it" : "them"}.
          </p>
          <ShowEvidenceButton names={[REMARKS]} about="the text in question" />
        </div>
        <div className="space-y-2">
          {answers.map(({ isNo, label }, index) => (
            <label key={label} className="flex w-fit items-start gap-2">
              <input
                type="radio"
                name={REMARKS}
                checked={changeNothing === isNo}
                // An unanswered question starts at its first answer.
                data-open={(changeNothing === null && index === 0) || undefined}
                data-invalid={(Boolean(error) && index === 0) || undefined}
                onFocus={() => show([REMARKS])}
                onChange={() => onAnswer(isNo)}
                className="mt-0.5 size-4 shrink-0 accent-primary"
              />
              <span>{label}</span>
            </label>
          ))}
        </div>
        {error && (
          <p id="remarks-error" className="font-medium text-destructive-text">
            {error}
          </p>
        )}
      </div>
    </fieldset>
  );
}
