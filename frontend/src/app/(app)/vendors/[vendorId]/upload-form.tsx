"use client";

import dynamic from "next/dynamic";
import {
  startTransition,
  useActionState,
  useEffect,
  useRef,
  useState,
} from "react";

import { DateInput } from "@/components/date-input";
import { FormError } from "@/components/form-error";
import { SubmitButton } from "@/components/submit-button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { Uploads } from "@/lib/api/vendors";
import { readUsDate, writeUsDate } from "@/lib/dates";
import type { ActionResult } from "@/lib/explain-problem";
import { useHydrated } from "@/lib/use-hydrated";

import { upload } from "../actions";
import { UploadsLeft } from "./uploads-left";

// The API has the same limit. Checked here too, because our web server refuses to pass on a
// larger request at all.
const MAX_FILE_BYTES = 4 * 1024 * 1024;
const TOO_LARGE = "The file is larger than 4 MB. Please choose another one.";

// Looking at a file must never keep anyone from uploading it.
const MAX_LOOKING_MS = 5000;

// Only once a file is chosen, because it is large. Its worker exists only in a browser.
const FilePreview = dynamic(() => import("./file-preview"), { ssr: false });

interface Choice {
  // The same file can be chosen again after a change, so each choice counts.
  number: number;
  file: File;
  /** Why it cannot be read, as far as the browser can tell. */
  problem?: string;
  /** The same, once the browser has looked. */
  looked: Promise<string | undefined>;
  finishLooking: (problem?: string) => void;
}

export function UploadForm({
  vendorId,
  uploads,
}: {
  vendorId: string;
  uploads: Uploads | null;
}) {
  const fileRef = useRef<HTMLInputElement>(null);
  const dateRef = useRef<HTMLInputElement>(null);
  // Kept, so that a page left open past midnight does not replace the chosen date.
  const [today] = useState(() => localDate(new Date()));
  const defaultDate = useHydrated() ? writeUsDate(today) : "";
  const [typedDate, setTypedDate] = useState<string>();
  const [isWrongDate, setIsWrongDate] = useState(false);
  const day = typedDate ?? defaultDate;
  const [choice, setChoice] = useState<Choice>();
  const [result, submit, pending] = useActionState(
    async (_previous: ActionResult, form: FormData): Promise<ActionResult> => {
      // A slow connection can still be loading what looks at it. The form then shows the problem.
      if (choice && (await within(MAX_LOOKING_MS, choice.looked))) return {};
      return upload(vendorId, form);
    },
    {},
  );

  // A file can be chosen before this code has loaded, and a browser can restore one.
  useEffect(() => {
    const input = fileRef.current;
    if (input?.files?.length) {
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
  }, []);

  function choose(file: File | undefined) {
    if (!file) return setChoice(undefined);
    let finishLooking: Choice["finishLooking"] = () => {};
    const looked = new Promise<string | undefined>((resolve) => {
      finishLooking = resolve;
    });
    setChoice((previous) => ({
      number: (previous?.number ?? 0) + 1,
      file,
      ...(file.size > MAX_FILE_BYTES && { problem: TOO_LARGE }),
      looked,
      finishLooking,
    }));
  }

  function report({ number, finishLooking }: Choice, problem?: string) {
    finishLooking(problem);
    if (!problem) return;
    // An answer about an earlier file comes too late.
    setChoice((current) =>
      current?.number === number ? { ...current, problem } : current,
    );
  }

  return (
    <form
      // Not "action", which would also clear the chosen file after an error.
      onSubmit={(event) => {
        event.preventDefault();
        // It would only use up one of the day's uploads.
        if (choice?.problem) return fileRef.current?.focus();
        const date = readUsDate(day);
        const isWrong = !date || date < "2000" || date >= "2100";
        setIsWrongDate(isWrong);
        if (isWrong) return dateRef.current?.focus();
        const form = new FormData(event.currentTarget);
        form.set("as_of", date);
        startTransition(() => submit(form));
      }}
      aria-labelledby="upload"
    >
      <Card>
        <CardHeader>
          <CardTitle id="upload">Upload a certificate</CardTitle>
        </CardHeader>
        <div className="space-y-5 p-5">
          <div className="space-y-2">
            <Label htmlFor="certificate">PDF file</Label>
            {choice && choice.file.size <= MAX_FILE_BYTES && (
              <FilePreview
                key={choice.number}
                file={choice.file}
                onLooked={(problem) => report(choice, problem)}
              />
            )}
            <Input
              ref={fileRef}
              id="certificate"
              name="certificate"
              type="file"
              accept="application/pdf,.pdf"
              // A browser also takes a file that is dropped on it.
              className="h-auto cursor-pointer border-dashed bg-muted/50 px-3 py-6 file:mr-3 file:h-8 file:cursor-pointer file:rounded-md file:border file:border-solid file:border-border file:bg-card file:px-3 hover:bg-accent"
              aria-describedby="certificate-problem certificate-uploads certificate-hint"
              aria-invalid={Boolean(choice?.problem)}
              onChange={(event) => choose(event.target.files?.[0])}
              required
            />
            <div id="certificate-problem">
              <FormError>{choice?.problem}</FormError>
            </div>
            {uploads && (
              <div id="certificate-uploads">
                <UploadsLeft {...uploads} />
              </div>
            )}
            <p id="certificate-hint" className="text-sm text-muted-foreground">
              A US certificate of liability insurance, usually the ACORD 25
              form. Choose a file or drop it here. Up to 4 MB and 5 pages. Leave
              out attachments, because too much text is refused. Upload only
              certificates that you may share. An outside AI service reads them.
            </p>
          </div>
          <div className="space-y-2">
            <Label htmlFor="as_of">Check coverage on</Label>
            <DateInput
              ref={dateRef}
              id="as_of"
              about="Check coverage on"
              value={day}
              onValue={(text) => {
                setTypedDate(text);
                setIsWrongDate(false);
              }}
              aria-describedby="as-of-hint as-of-problem"
              aria-invalid={isWrongDate}
              required
            />
            <div id="as-of-problem">
              <FormError>
                {isWrongDate
                  ? "Enter a date between 2000 and 2099 as MM/DD/YYYY, such as 07/31/2027."
                  : null}
              </FormError>
            </div>
            <p id="as-of-hint" className="text-sm text-muted-foreground">
              Usually the day work starts.
            </p>
          </div>
          <FormError>{pending ? null : result.error}</FormError>
          <SubmitButton pending={pending}>
            {pending ? "Uploading…" : "Upload and check"}
          </SubmitButton>
        </div>
      </Card>
    </form>
  );
}

/** What the promise gives, or nothing if that takes too long. */
function within<T>(ms: number, promise: Promise<T>): Promise<T | undefined> {
  const tooLong = new Promise<undefined>((resolve) => {
    setTimeout(() => resolve(undefined), ms);
  });
  return Promise.race([promise, tooLong]);
}

function localDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}
